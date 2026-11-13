"""S11 durable queue: validation, worker operations, snapshots, bounded ZIP export.

Run exactly one `python manage.py run_batch_worker` process in local dev.
Jobs survive a Django restart; running tasks are reset when the worker restarts.
The UUID is a bearer capability: do not expose it outside the trusted local LAN.
"""
import io
import json
import logging
import time
import zipfile
from collections import Counter
from pathlib import PurePosixPath

from django.core.files.base import ContentFile
from django.utils import timezone
from PIL import Image

from vision.core.executor import execute
from vision.core.image_io import read_image
from vision.core.registry import REGISTRY, validate_parameters
from vision.models import BatchJob, BatchTask

logger = logging.getLogger(__name__)
MAX_BATCH_IMAGES = 12
MAX_BATCH_BYTES = 60 * 1024 * 1024
PNG_RESULT_TYPES = {"MASK", "OVERLAY", "ANALYSIS", "SPECTRUM", "DETAIL", "SCAN", "OCR", "COLORMAP"}


class BatchError(ValueError):
    pass


def validate_batch(method_id: str, supplied: dict, images: list) -> dict:
    if method_id not in REGISTRY:
        raise BatchError("Неизвестный метод обработки")
    if "REFERENCE_IMAGE" in REGISTRY[method_id].input_types:
        raise BatchError("Пакетная очередь принимает только методы с одной фотографией")
    if not 1 <= len(images) <= MAX_BATCH_IMAGES:
        raise BatchError("Выберите от 1 до 12 фотографий")
    if sum(file.size for file in images) > MAX_BATCH_BYTES:
        raise BatchError("Суммарный размер фотографий превышает 60 МиБ")
    # Validate before storing data; keep normalized strings for the shared executor.
    try:
        validate_parameters(method_id, supplied)
    except Exception as exc:
        raise BatchError("Проверьте параметры метода") from exc
    return {str(key): str(value) for key, value in supplied.items()}


def create_batch(method_id: str, supplied: dict, images: list) -> BatchJob:
    from vision.core.image_io import InvalidImage

    params = validate_batch(method_id, supplied, images)
    # Reject corrupt/oversized uploads *before* persisting any files.
    for upload in images:
        try:
            read_image(upload)
            upload.seek(0)
        except (InvalidImage, OSError, ValueError) as exc:
            raise BatchError("Фотография недоступна или имеет недопустимый формат") from exc
    job = BatchJob.objects.create(method_id=method_id, parameters=params)
    created = []
    try:
        for index, upload in enumerate(images, start=1):
            # FileField storage normalizes path, and UUID prefix prevents collisions.
            original = PurePosixPath(upload.name.replace("\\", "/")).name
            source_name = f"{job.id.hex}_{index}_{original[-70:]}"
            task = BatchTask(job=job, position=index, original_name=original[:120])
            task.source.save(source_name, upload, save=False)
            created.append(task)
            task.save()
        return job
    except Exception:
        # DB and FileField storage are not transactional together.
        for task in created:
            if task.source:
                task.source.delete(save=False)
        job.delete()
        raise


def status_payload(job: BatchJob) -> dict:
    tasks = list(job.tasks.all())
    counts = Counter(task.status for task in tasks)
    waiting = counts[BatchTask.Status.QUEUED]
    running = counts[BatchTask.Status.RUNNING]
    saved = counts[BatchTask.Status.SAVED]
    failed = counts[BatchTask.Status.FAILED]
    cancelled = counts[BatchTask.Status.CANCELLED]
    if running:
        status = "running"
    elif waiting and not job.cancel_requested:
        status = "queued"
    elif saved and not (failed or cancelled or waiting):
        status = "completed"
    elif job.cancel_requested and not saved and not failed:
        status = "cancelled"
    elif waiting:
        status = "queued"
    else:
        status = "completed_with_errors"
    return {
        "id": str(job.id), "method": job.method_id, "status": status,
        "cancel_requested": job.cancel_requested, "total": len(tasks),
        "finished": saved + failed + cancelled, "saved": saved, "failed": failed,
        "cancelled": cancelled, "created_at": job.created_at.isoformat(),
        "items": [{"id": str(t.id), "index": t.position, "name": t.original_name,
                   "status": t.status, "error": t.error, "duration_ms": t.duration_ms,
                   "has_result": bool(t.result)} for t in tasks],
    }


def request_cancel(job: BatchJob) -> None:
    BatchJob.objects.filter(pk=job.pk).update(cancel_requested=True)
    BatchTask.objects.filter(job=job, status=BatchTask.Status.QUEUED).update(
        status=BatchTask.Status.CANCELLED, error="Отменено пользователем", finished_at=timezone.now())


def retry_failed(job: BatchJob) -> int:
    if BatchTask.objects.filter(job=job, status=BatchTask.Status.RUNNING).exists():
        raise BatchError("Дождитесь завершения текущей обработки")
    count = BatchTask.objects.filter(job=job, status__in=[BatchTask.Status.FAILED, BatchTask.Status.CANCELLED]).update(
        status=BatchTask.Status.QUEUED, error="", duration_ms=None,
        started_at=None, finished_at=None)
    if count:
        BatchJob.objects.filter(pk=job.pk).update(cancel_requested=False)
    return count


def requeue_interrupted_tasks() -> int:
    """Call once before starting the *single* dev worker, not on each web request."""
    return BatchTask.objects.filter(status=BatchTask.Status.RUNNING).update(
        status=BatchTask.Status.QUEUED, error="Возобновлено после перезапуска worker",
        started_at=None, finished_at=None)


def process_next_task() -> bool:
    """Process at most one item; return False if nothing is ready."""
    # CAS update protects an individual task against duplicate claims.
    queued_ids = BatchTask.objects.filter(
        status=BatchTask.Status.QUEUED, job__cancel_requested=False).order_by(
            "job__created_at", "position").values_list("pk", flat=True)[:16]
    claimed_id = None
    for task_id in queued_ids:
        if BatchTask.objects.filter(pk=task_id, status=BatchTask.Status.QUEUED,
                                    job__cancel_requested=False).update(
                                        status=BatchTask.Status.RUNNING, started_at=timezone.now(), error=""):
            claimed_id = task_id
            break
    if claimed_id is None:
        return False

    task = BatchTask.objects.select_related("job").get(pk=claimed_id)
    start = time.monotonic()
    try:
        if task.job.cancel_requested:
            raise InterruptedError("Отменено пользователем")
        task.source.open("rb")
        try:
            image = read_image(task.source)
        finally:
            task.source.close()
        processed = execute(image, task.job.method_id, task.job.parameters)
        force_png = ("A" in processed.getbands() or task.job.method_id == "posterize_effect"
                     or REGISTRY[task.job.method_id].result_type in PNG_RESULT_TYPES)
        buffer = io.BytesIO()
        if force_png:
            processed.save(buffer, format="PNG")
        else:
            processed.convert("RGB").save(buffer, format="JPEG", quality=95)
        if BatchJob.objects.filter(pk=task.job_id, cancel_requested=True).exists():
            raise InterruptedError("Отменено пользователем")
        extension = "png" if force_png else "jpg"
        task.result.save(f"result_{task.id.hex}.{extension}", ContentFile(buffer.getvalue()), save=False)
        task.status = BatchTask.Status.SAVED
        task.error = ""
    except InterruptedError:
        task.status = BatchTask.Status.CANCELLED
        task.error = "Отменено пользователем"
    except Exception as exc:
        logger.exception("Batch image failed: job=%s item=%s", task.job_id, task.id)
        task.status = BatchTask.Status.FAILED
        # Do not expose stack traces or local file paths through the API.
        task.error = "Не удалось обработать изображение; проверьте метод и параметры"
    finally:
        task.duration_ms = max(0, round((time.monotonic() - start) * 1000))
        task.finished_at = timezone.now()
        task.save(update_fields=["result", "status", "error", "duration_ms", "finished_at"])
    return True


def write_results_zip(job: BatchJob, stream) -> int:
    tasks = list(job.tasks.filter(status=BatchTask.Status.SAVED).exclude(result=""))
    if not tasks:
        raise BatchError("Нет результатов для экспорта")
    manifest = {"schema": 1, "job_id": str(job.id), "method": job.method_id,
                "parameters": job.parameters, "results": []}
    # JPEG/PNG already compressed; ZIP_STORED avoids CPU spikes.
    with zipfile.ZipFile(stream, "w", zipfile.ZIP_STORED, allowZip64=True) as archive:
        for task in tasks:
            ext = "png" if task.result.name.lower().endswith(".png") else "jpg"
            safe_name = f"results/image_{task.position:02d}.{ext}"
            with archive.open(safe_name, "w") as output:
                task.result.open("rb")
                try:
                    for chunk in task.result.chunks(chunk_size=65536):
                        output.write(chunk)
                finally:
                    task.result.close()
            manifest["results"].append({"file": safe_name, "source": task.original_name,
                                        "duration_ms": task.duration_ms})
        archive.writestr("manifest.json", json.dumps(manifest, ensure_ascii=False, indent=2).encode("utf-8"))
    return len(tasks)
