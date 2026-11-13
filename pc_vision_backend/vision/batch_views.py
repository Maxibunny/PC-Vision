"""Small local-only REST API for durable S11 batch processing."""
import json
import tempfile

from django.http import FileResponse, JsonResponse
from django.shortcuts import get_object_or_404
from django.views.decorators.csrf import csrf_exempt
from django.views.decorators.http import require_GET, require_POST

from vision.batch_queue import BatchError, create_batch, request_cancel, retry_failed, status_payload, write_results_zip
from vision.models import BatchJob


def fail(message: str, code: str = "INVALID_BATCH", status: int = 400):
    return JsonResponse({"code": code, "error": message, "user_message": message}, status=status)


@csrf_exempt
@require_POST
def create(request):
    files = request.FILES.getlist("images")
    raw = request.POST.get("parameters", "{}")
    try:
        if len(raw) > 16_384:
            raise BatchError("Слишком большой набор параметров")
        parameters = json.loads(raw)
        if (not isinstance(parameters, dict) or len(parameters) > 64 or not all(
            isinstance(k, str) and len(k) <= 80 and
            isinstance(v, (str, int, float, bool)) and len(str(v)) <= 1024
            for k, v in parameters.items()
        )):
            raise BatchError("Параметры должны быть JSON-объектом со скалярными значениями")
        method = request.POST.get("method", "")
        job = create_batch(method, parameters, files)
        return JsonResponse(status_payload(job), status=201)
    except (BatchError, ValueError, TypeError):
        return fail("Проверьте фотографии, метод и параметры очереди")


def get_job(request, job_id):
    # Random UUID is the access token in the local development environment.
    return get_object_or_404(BatchJob, pk=job_id)


@require_GET
def detail(request, job_id):
    return JsonResponse(status_payload(get_job(request, job_id)))


@csrf_exempt
@require_POST
def cancel(request, job_id):
    job = get_job(request, job_id)
    request_cancel(job)
    job.refresh_from_db()
    return JsonResponse(status_payload(job))


@csrf_exempt
@require_POST
def retry(request, job_id):
    job = get_job(request, job_id)
    try:
        count = retry_failed(job)
    except BatchError as exc:
        return fail(str(exc), "BATCH_RUNNING", 409)
    job.refresh_from_db()
    payload = status_payload(job)
    payload["requeued"] = count
    return JsonResponse(payload)


@require_GET
def download(request, job_id):
    job = get_job(request, job_id)
    # Rolls over to disk beyond 4 MiB; FileResponse closes it after transmission.
    output = tempfile.SpooledTemporaryFile(max_size=4 * 1024 * 1024, mode="w+b")
    try:
        write_results_zip(job, output)
        output.seek(0)
        return FileResponse(output, as_attachment=True, filename=f"pcvision_{job.id.hex[:12]}.zip",
                            content_type="application/zip")
    except BatchError as exc:
        output.close()
        return fail(str(exc), "NO_BATCH_RESULTS", 409)
    except Exception:
        output.close()
        raise
