"""S25: real MCP transport for durable single-image pipelines, without resizing.

Small images travel via tools/call base64; large ones use the shared, private
same-host MCP UUID store. Neither transport accepts a caller-provided file path.
MCP failures never fall back to local processing. Persist only verified PNG bytes.
"""
import asyncio
import base64
import hashlib
import io
import logging
import uuid

from pcvision_mcp.storage import (MCPImageStore, MAX_TRANSFER_BYTES,
                                  MAX_TRANSFER_PIXELS, MAX_PIPELINE_BYTES)
from vision.core.registry import validate_parameters, REGISTRY
from vision.core.image_io import read_image

logger = logging.getLogger(__name__)


class PipelineMCPError(RuntimeError):
    pass


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def _meta(response, key="image"):
    data = response.get(key) if isinstance(response, dict) and response.get("ok") is True else None
    if not isinstance(data, dict):
        raise PipelineMCPError("MCP отклонил запрос")
    return data


def _id(meta):
    value = meta.get("image_id")
    if not isinstance(value, str) or str(uuid.UUID(value)) != value:
        raise PipelineMCPError("MCP вернул некорректный UUID")
    return value


def _verified(raw, mime, size_limit=MAX_PIPELINE_BYTES):
    if not raw or len(raw) > size_limit:
        raise PipelineMCPError("Недопустимый размер изображения")
    stream = io.BytesIO(raw)
    stream.size, stream.content_type = len(raw), mime
    return read_image(stream, max_bytes=size_limit)


def choose_call(tools, method_id, parameters, image_id):
    """Prefer typed wrappers. Legacy Canny/Gray World signatures are incomplete;
    use the MCP universal tool if a typed signature cannot carry every parameter.
    Never silently discard parameters or substitute the local executor.
    """
    tool = "cv_" + method_id
    schema = tools.get(tool, {}).get("input_schema", {})
    if not schema:
        raise PipelineMCPError("MCP не предоставил схему " + tool)
    args = {"image_id": image_id, **parameters}
    properties = schema.get("properties", {})
    required = set(schema.get("required", []))
    if set(args) <= set(properties) and required <= set(args):
        return tool, args
    universal = tools.get("apply_cv_method", {}).get("input_schema", {})
    args = {"image_id": image_id, "method_id": method_id, "parameters": parameters}
    if not universal or not set(args) <= set(universal.get("properties", {})) or not set(universal.get("required", [])) <= set(args):
        raise PipelineMCPError("MCP не предоставил полную схему параметров")
    return "apply_cv_method", args


async def execute_mcp(raw, mime, sha256, method_id, parameters, *, client=None, store=None):
    if method_id not in REGISTRY or "REFERENCE_IMAGE" in REGISTRY[method_id].input_types:
        raise PipelineMCPError("Требуется CV-метод с одним изображением")
    parameters = validate_parameters(method_id, parameters)
    if digest(raw) != sha256:
        raise PipelineMCPError("SHA-256 исходной версии не совпадает")
    image = _verified(raw, mime)
    if client is None:
        from pcvision_mcp.client import PCVisionMCPClient
        client = PCVisionMCPClient()
    if store is None:
        store = MCPImageStore()
    source_id = result_id = None
    try:
        tools = {entry["name"]: entry for entry in await asyncio.wait_for(client.list_tools(), 15)}
        if "pipeline" not in tools.get("ingest_image", {}).get("input_schema", {}).get("properties", {}):
            raise PipelineMCPError("Требуется обновлённый MCP-сервер S25")
        if len(raw) <= MAX_TRANSFER_BYTES and image.width * image.height <= MAX_TRANSFER_PIXELS:
            source = _meta(await asyncio.wait_for(client.call_tool("ingest_image", {
                "image_base64": base64.b64encode(raw).decode("ascii"), "mime_type": mime,
                "sha256": sha256, "pipeline": True}), 60))
            input_transport = "mcp_base64"
        else:
            source = store.stage_pipeline(raw, mime, sha256)
            input_transport = "private_uuid"
        source_id = _id(source)
        if source.get("kind") != "pipeline_upload" or source.get("sha256") != sha256:
            raise PipelineMCPError("MCP вернул неверные метаданные входа")
        tool, args = choose_call(tools, method_id, parameters, source_id)
        reply = await asyncio.wait_for(client.call_tool(tool, args), 300)
        meta = _meta(reply)
        result_id = _id(meta)
        if (result_id == source_id or reply.get("result_id") != result_id
                or reply.get("method_id") != method_id or meta.get("method_id") != method_id
                or meta.get("kind") != "pipeline_result" or meta.get("source_id") != source_id
                or meta.get("mime_type") != "image/png" or meta.get("parameters") != parameters):
            raise PipelineMCPError("MCP вернул несогласованный результат")
        size = meta.get("bytes")
        if type(size) is not int or not 0 < size <= MAX_PIPELINE_BYTES:
            raise PipelineMCPError("MCP превысил лимит размера результата")
        if size <= MAX_TRANSFER_BYTES:
            returned = _meta(await asyncio.wait_for(client.call_tool("get_result_image", {"image_id": result_id}), 60))
            encoded = returned.get("image_base64")
            if (returned.get("image_id") != result_id or returned.get("mime_type") != "image/png"
                    or returned.get("sha256") != meta.get("sha256") or not isinstance(encoded, str)
                    or len(encoded) > 4 * ((MAX_TRANSFER_BYTES + 2) // 3)):
                raise PipelineMCPError("Некорректный MCP-ответ с изображением")
            output = base64.b64decode(encoded, validate=True)
            output_transport = "mcp_base64"
        else:
            stored = store.get_metadata(result_id)
            if stored != meta:
                raise PipelineMCPError("Метаданные общего MCP-хранилища не совпадают")
            output = store._verified_content(result_id, stored)
            output_transport = "private_uuid"
        if len(output) != size or digest(output) != meta.get("sha256"):
            raise PipelineMCPError("SHA-256 результата не совпадает")
        decoded = _verified(output, "image/png")
        if decoded.size != (meta.get("width"), meta.get("height")):
            raise PipelineMCPError("Размеры результата не совпадают")
        trace = {"backend": "mcp", "tool": tool, "source_id": source_id, "result_id": result_id,
                 "input_transport": input_transport, "output_transport": output_transport,
                 "input_sha256": sha256, "output_sha256": digest(output),
                 "input_size": list(image.size), "output_size": list(decoded.size)}
        return output, decoded.size, trace
    finally:
        # No permanent dependency on the temporary store once bytes are downloaded.
        # A timed-out server call may still create an orphan; the existing prune tool
        # removes stale temporary files after services are stopped.
        for identifier in (result_id, source_id):
            if identifier:
                try:
                    store.release_pipeline(identifier)
                except Exception:
                    logger.warning("Could not release temporary MCP image %s", identifier, exc_info=True)


def run_mcp(*args, **kwargs):
    return asyncio.run(execute_mcp(*args, **kwargs))
