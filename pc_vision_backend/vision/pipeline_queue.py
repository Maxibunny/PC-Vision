"""Durable S23 queue. Called only by the existing OS-locked worker.

Each result, step and version is committed together. A restart resumes the first
uncommitted step; earlier outputs are immutable. CV runs outside DB transactions.
"""
import io
import logging
import time

from django.db import transaction, OperationalError
from django.utils import timezone

from vision.core.executor import execute
from vision.core.image_io import read_image
from vision.pipeline_mcp import run_mcp
from vision.models import EditRun, EditStep, ImageAsset, ImageVersion, PhotoProject
from vision.project_views import MAX_RESULT_BYTES, _save_asset

logger = logging.getLogger(__name__)
ACTIVE = (EditRun.Status.PLANNED, EditRun.Status.RUNNING)


def _claim():
    candidate = EditRun.objects.filter(status__in=ACTIVE, base_version__isnull=False).order_by(
        "created_at", "id").values_list("pk", flat=True).first()
    if candidate is None:
        return None
    with transaction.atomic():
        # A write first avoids SQLite read-to-write promotion races.
        if not EditRun.objects.filter(pk=candidate, status__in=ACTIVE).update(status=EditRun.Status.RUNNING):
            return None
        run = EditRun.objects.get(pk=candidate)
        last = run.steps.filter(status="done").order_by("-position").first()
        position = last.position + 1 if last else 0
        parent_id = last.output_version_id if last else run.base_version_id
        spec = run.plan[position]
        step, _ = EditStep.objects.get_or_create(run=run, position=position, defaults={
            "input_version_id": parent_id, "method_id": spec["method_id"],
            "parameters": spec["parameters"], "status": "running"})
        return step.pk, run.pk


def _fail(run_id, step_id, backend="local"):
    message = ("Не удалось выполнить шаг через MCP. Проверьте MCP-сервер и журнал worker; локальной подмены нет."
               if backend == "mcp" else "Не удалось выполнить шаг обработки. Проверьте параметры и журнал worker.")
    with transaction.atomic():
        if EditRun.objects.filter(pk=run_id, status=EditRun.Status.RUNNING).update(
                status=EditRun.Status.FAILED, finished_at=timezone.now(),
                error=message):
            EditStep.objects.filter(pk=step_id, status="running").update(status="failed")


def process_next_pipeline():
    claimed = _claim()
    if claimed is None:
        return False
    step_id, run_id = claimed
    saved_asset = None
    backend = "local"
    try:
        step = EditStep.objects.select_related("input_version__asset", "run").get(pk=step_id)
        parent = step.input_version
        backend = step.run.execution_backend
        start = time.monotonic()
        if backend == "mcp":
            with parent.asset.file.open("rb") as source:
                source_bytes = source.read(MAX_RESULT_BYTES + 1)
            if len(source_bytes) > MAX_RESULT_BYTES:
                raise ValueError("Вход больше 48 МиБ")
            raw, result_size, trace = run_mcp(source_bytes, parent.asset.content_type,
                parent.asset.sha256, step.method_id, step.parameters)
        else:
            with parent.asset.file.open("rb") as source:
                image = read_image(source, max_bytes=MAX_RESULT_BYTES)
            result = execute(image, step.method_id, step.parameters)
            if result.mode not in ("RGB", "RGBA", "L", "LA", "P", "1"):
                result = result.convert("RGBA" if "A" in result.getbands() else "RGB")
            stream = io.BytesIO()
            result.save(stream, format="PNG")
            raw = stream.getvalue()
            result_size = result.size
            trace = {"backend": "local"}
        if len(raw) > MAX_RESULT_BYTES:
            raise ValueError("Результат больше 48 МиБ")
        duration = round((time.monotonic() - start) * 1000)
        with transaction.atomic():
            # Cancellation (or deletion after cancellation) discards in-flight output.
            if not EditRun.objects.filter(pk=run_id, status=EditRun.Status.RUNNING).update(status=EditRun.Status.RUNNING):
                return True
            run = EditRun.objects.select_related("project").get(pk=run_id)
            step = EditStep.objects.get(pk=step_id, status="running")
            saved_asset = _save_asset(run.project, raw, role=ImageAsset.Role.RESULT,
                                      content_type="image/png", size=result_size)
            version = ImageVersion.objects.create(project=run.project, asset=saved_asset,
                parent_id=step.input_version_id, method_id=step.method_id,
                parameters=step.parameters, duration_ms=duration)
            step.output_version = version
            step.status = "done"
            step.execution_trace = trace
            step.save(update_fields=["output_version", "status", "execution_trace"])
            if step.position + 1 == len(run.plan):
                # Don't overwrite a version the user selected/created while the run worked.
                run.activated = bool(PhotoProject.objects.filter(pk=run.project_id,
                    current_version_id=run.base_version_id).update(current_version=version, updated_at=timezone.now()))
                run.status = EditRun.Status.DONE
                run.finished_at = timezone.now()
                run.save(update_fields=["activated", "status", "finished_at"])
        return True
    except OperationalError:
        # Lock contention is transient. Keep the step running; retry at next poll.
        if saved_asset is not None:
            saved_asset.file.delete(save=False)
        raise
    except Exception:
        if saved_asset is not None:
            saved_asset.file.delete(save=False)
        logger.exception("Pipeline failed: run=%s step=%s", run_id, step_id)
        _fail(run_id, step_id, backend)
        return True
