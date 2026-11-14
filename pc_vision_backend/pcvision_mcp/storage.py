"""Private, ID-only image storage used by the local MCP proof of concept.

No tool accepts a filesystem path or URL from an MCP caller. UUIDs are resolved
strictly inside this directory. This is *not* a multi-user/authenticated store.
"""
from __future__ import annotations

import base64
import hashlib
import io
import json
import os
from pathlib import Path
import tempfile
import time
import uuid

from PIL import Image, ImageOps

from vision.core.image_io import InvalidImage, read_image

MAX_TRANSFER_BYTES = 4 * 1024 * 1024
MAX_TRANSFER_PIXELS = 2_000_000
MAX_RESULT_BYTES = 16 * 1024 * 1024
MAX_STORE_BYTES = 256 * 1024 * 1024


class MCPImageError(ValueError):
    """Expected, user-facing error with a stable machine-readable code."""

    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def _uuid(value: str) -> str:
    try:
        item = uuid.UUID(value)
        if str(item) != value:
            raise ValueError
        return str(item)
    except (ValueError, AttributeError, TypeError) as exc:
        raise MCPImageError("INVALID_ID", "Требуется идентификатор UUID изображения") from exc


def _root() -> Path:
    default = Path(__file__).resolve().parents[1] / "pcvision_mcp_private"
    root = Path(os.environ.get("PCVISION_MCP_STORAGE_DIR", str(default))).expanduser().resolve()
    root.mkdir(parents=True, exist_ok=True)
    return root


def _save_bytes(destination: Path, raw: bytes) -> None:
    # Atomic replacement makes partially-written images invisible to readers.
    with tempfile.NamedTemporaryFile(dir=destination.parent, prefix=".mcp_", delete=False) as file:
        temp_name = Path(file.name)
        try:
            file.write(raw)
            file.flush()
            os.fsync(file.fileno())
        except BaseException:
            temp_name.unlink(missing_ok=True)
            raise
    try:
        os.replace(temp_name, destination)
    finally:
        temp_name.unlink(missing_ok=True)


class _Upload:
    def __init__(self, data: bytes, mime: str):
        self._data = data
        self.size = len(data)
        self.content_type = mime

    def read(self, max_bytes: int) -> bytes:
        return self._data[:max_bytes]


class MCPImageStore:
    def __init__(self, base: Path | None = None):
        self.base = (base or _root()).resolve()
        self.base.mkdir(parents=True, exist_ok=True)

    def _paths(self, image_id: str) -> tuple[Path, Path]:
        valid = _uuid(image_id)
        return self.base / f"{valid}.image", self.base / f"{valid}.json"

    def _space_used(self) -> int:
        return sum(path.stat().st_size for path in self.base.iterdir() if path.is_file() and path.suffix == ".image")

    def _save(self, image: Image.Image, data: bytes, mime: str, kind: str, *,
              source_id: str | None = None, method_id: str | None = None,
              parameters: dict | None = None, extra: dict | None = None) -> dict:
        if len(data) > MAX_RESULT_BYTES:
            raise MCPImageError("OUTPUT_TOO_LARGE", "Результат превышает допустимый размер файла")
        if self._space_used() + len(data) > MAX_STORE_BYTES:
            raise MCPImageError("STORAGE_FULL", "Лимит локального MCP-хранилища достигнут")
        image_id = str(uuid.uuid4())
        image_path, metadata_path = self._paths(image_id)
        meta = {
            "image_id": image_id, "kind": kind, "mime_type": mime,
            "width": image.width, "height": image.height, "bytes": len(data),
            "sha256": hashlib.sha256(data).hexdigest(), "created_at": int(time.time()),
            "source_id": source_id, "method_id": method_id,
            "parameters": parameters or {}, "extra": extra or {},
        }
        try:
            _save_bytes(image_path, data)
            _save_bytes(metadata_path, json.dumps(meta, ensure_ascii=False, allow_nan=False).encode("utf-8"))
        except Exception:
            image_path.unlink(missing_ok=True)
            metadata_path.unlink(missing_ok=True)
            raise
        return meta

    def ingest_base64(self, encoded: str, mime_type: str, sha256: str = "") -> dict:
        if mime_type not in ("image/png", "image/jpeg", "image/webp"):
            raise MCPImageError("INVALID_MIME", "Разрешены только PNG, JPEG и WebP")
        if not isinstance(encoded, str) or len(encoded) > 4 * ((MAX_TRANSFER_BYTES + 2) // 3) + 4:
            raise MCPImageError("IMAGE_TOO_LARGE", "MCP передаёт не более 4 МиБ бинарных данных")
        if sha256 and (len(sha256) != 64 or any(c not in "0123456789abcdef" for c in sha256)):
            raise MCPImageError("INVALID_SHA256", "sha256 должен быть 64-символьной hex-строкой")
        try:
            data = base64.b64decode(encoded, validate=True)
        except (ValueError, base64.binascii.Error) as exc:
            raise MCPImageError("INVALID_BASE64", "Некорректная кодировка base64") from exc
        if not data or len(data) > MAX_TRANSFER_BYTES:
            raise MCPImageError("IMAGE_TOO_LARGE", "MCP передаёт не более 4 МиБ бинарных данных")
        actual = hashlib.sha256(data).hexdigest()
        if sha256 and sha256 != actual:
            raise MCPImageError("SHA256_MISMATCH", "Контрольная сумма изображения не совпала")
        try:
            image = read_image(_Upload(data, mime_type))
        except InvalidImage as exc:
            raise MCPImageError("INVALID_IMAGE", str(exc)) from exc
        if image.width * image.height > MAX_TRANSFER_PIXELS:
            raise MCPImageError("IMAGE_TOO_LARGE", "Передача MCP ограничена 2 млн пикселей")
        return self._save(image, data, mime_type, "upload")

    def _read_metadata(self, image_id: str) -> dict:
        """Read the UUID-bound record; distinguish missing from corrupted data."""
        image_path, metadata_path = self._paths(image_id)
        if not image_path.is_file() or not metadata_path.is_file():
            raise MCPImageError("IMAGE_NOT_FOUND", "Изображение не найдено в локальном MCP-хранилище")
        try:
            meta = json.loads(metadata_path.read_bytes())
        except (OSError, ValueError, TypeError, UnicodeDecodeError) as exc:
            raise MCPImageError("IMAGE_CORRUPT", "Метаданные MCP-изображения повреждены") from exc
        if (not isinstance(meta, dict) or meta.get("image_id") != image_id
                or meta.get("mime_type") not in ("image/png", "image/jpeg", "image/webp")
                or meta.get("kind") not in ("upload", "result")):
            raise MCPImageError("IMAGE_CORRUPT", "Метаданные MCP-изображения повреждены")
        return meta

    def get_metadata(self, image_id: str) -> dict:
        """Do not advertise a missing/corrupted image as a valid stored result."""
        meta = self._read_metadata(image_id)
        self._verified_content(image_id, meta)
        return meta

    def _verified_content(self, image_id: str, meta: dict | None = None) -> bytes:
        """Read only image bytes whose length and SHA-256 match their metadata."""
        metadata = meta if meta is not None else self._read_metadata(image_id)
        path, _ = self._paths(image_id)
        try:
            expected_size = metadata["bytes"]
            expected_hash = metadata["sha256"]
            if (type(expected_size) is not int or not 0 < expected_size <= MAX_RESULT_BYTES
                    or not isinstance(expected_hash, str) or len(expected_hash) != 64
                    or any(c not in "0123456789abcdef" for c in expected_hash)):
                raise ValueError("Invalid stored metadata")
            if path.stat().st_size != expected_size:
                raise ValueError("Stored size mismatch")
            data = path.read_bytes()
            if len(data) != expected_size or hashlib.sha256(data).hexdigest() != expected_hash:
                raise ValueError("Stored checksum mismatch")
            # A changed MIME metadata field must not cause MCP ImageContent to
            # advertise PNG bytes as JPEG (or vice versa).
            mime = metadata["mime_type"]
            signatures = {
                "image/png": data.startswith(b"\x89PNG\r\n\x1a\n"),
                "image/jpeg": data.startswith(b"\xff\xd8\xff"),
                "image/webp": data.startswith(b"RIFF") and data[8:12] == b"WEBP",
            }
            if not signatures.get(mime, False):
                raise ValueError("Stored MIME mismatch")
            return data
        except (OSError, KeyError, ValueError, TypeError) as exc:
            raise MCPImageError("IMAGE_CORRUPT", "Контрольная сумма или размер MCP-изображения не совпадает") from exc

    def load(self, image_id: str) -> Image.Image:
        meta = self._read_metadata(image_id)
        data = self._verified_content(image_id, meta)
        try:
            with Image.open(io.BytesIO(data)) as opened:
                if opened.width * opened.height > 12_000_000:
                    raise ValueError("Invalid pixel count")
                opened.load()
                oriented = ImageOps.exif_transpose(opened)
                has_alpha = "A" in oriented.getbands() or "transparency" in oriented.info
                return oriented.convert("RGBA" if has_alpha else "RGB")
        except (OSError, ValueError, Image.DecompressionBombError) as exc:
            raise MCPImageError("IMAGE_CORRUPT", "Сохранённое изображение повреждено") from exc

    def save_result(self, image: Image.Image, *, source_id: str,
                    method_id: str, parameters: dict, extra: dict | None = None,
                    force_png: bool = False) -> dict:
        buffer = io.BytesIO()
        if force_png or "A" in image.getbands():
            image.save(buffer, format="PNG")
            mime = "image/png"
        else:
            image.convert("RGB").save(buffer, format="JPEG", quality=95)
            mime = "image/jpeg"
        return self._save(image, buffer.getvalue(), mime, "result", source_id=source_id,
                          method_id=method_id, parameters=parameters, extra=extra)

    def image_base64(self, image_id: str) -> dict:
        meta = self._read_metadata(image_id)
        # Validate metadata first: malformed numeric types must not escape as TypeError.
        data = self._verified_content(image_id, meta)
        if len(data) > MAX_TRANSFER_BYTES:
            raise MCPImageError("IMAGE_TOO_LARGE", "Результат больше 4 МиБ: используйте идентификатор и отдельный транспорт")
        return {"image_id": image_id, "mime_type": meta["mime_type"],
                "image_base64": base64.b64encode(data).decode("ascii"),
                "sha256": meta["sha256"]}

    def prune_older_than(self, seconds: int) -> int:
        if seconds < 1:
            raise ValueError("Retention period must be positive")
        cutoff = int(time.time()) - seconds
        deleted = 0
        for metadata_path in self.base.glob("*.json"):
            try:
                record = json.loads(metadata_path.read_bytes())
                if int(record["created_at"]) >= cutoff:
                    continue
                # Never use an ID from arbitrary JSON to delete *another*
                # image record, even if a local metadata file was modified.
                if record["image_id"] != metadata_path.stem:
                    continue
                image_path, _ = self._paths(record["image_id"])
                image_path.unlink(missing_ok=True)
                metadata_path.unlink(missing_ok=True)
                deleted += 1
            except (OSError, KeyError, ValueError, TypeError, json.JSONDecodeError, MCPImageError):
                continue
        return deleted
