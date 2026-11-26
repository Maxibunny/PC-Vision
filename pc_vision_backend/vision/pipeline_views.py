"""Project-scoped explicit pipelines and persisted history (S23)."""
from django.core.exceptions import ValidationError
from django.db import transaction
from django.db.models import F
from django.http import JsonResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from django.views.decorators.csrf import csrf_exempt

from vision.models import EditRun, ImageVersion, PhotoProject
from vision.pipeline_plan import normalize_plan
from vision.pipeline_queue import ACTIVE
from vision.project_views import _access_error, _error, _json_body, _version_data


def pipeline_health(request):
    if request.method != "GET":
        return _error("METHOD_NOT_ALLOWED", "Требуется GET", 405)
    return JsonResponse({"status": "ok", "pipeline_protocol": 2, "mcp_pipeline": True})


def _run_data(run):
    steps = list(run.steps.select_related("output_version__asset").order_by("position"))
    done = [s for s in steps if s.status == "done"]
    return {"id": str(run.pk), "project_id": str(run.project_id),
            "base_version_id": str(run.base_version_id), "prompt": run.prompt,
            "status": run.status, "error": run.error, "execution_backend": run.execution_backend, "activated": run.activated,
            "plan": run.plan, "completed_steps": len(done), "total_steps": len(run.plan),
            "created_at": run.created_at.isoformat(),
            "finished_at": run.finished_at.isoformat() if run.finished_at else None,
            "result_version_id": str(done[-1].output_version_id) if done else None,
            "steps": [{"position": s.position, "method_id": s.method_id,
                       "parameters": s.parameters, "status": s.status, "execution_trace": s.execution_trace,
                       "input_version_id": str(s.input_version_id),
                       "output_version": _version_data(s.output_version) if s.output_version else None}
                      for s in steps]}


@csrf_exempt
def runs(request, project_id):
    denied = _access_error(request)
    if denied is not None:
        return denied
    if request.method == "GET":
        project = get_object_or_404(PhotoProject, pk=project_id)
        return JsonResponse({"runs": [_run_data(r) for r in project.runs.filter(
            base_version__isnull=False).order_by("-created_at", "-id")[:100]]})
    if request.method != "POST":
        return _error("METHOD_NOT_ALLOWED", "Требуется GET или POST", 405)
    try:
        data = _json_body(request)
        plan = normalize_plan(data.get("steps"))
        backend = data.get("execution_backend", "local")
        if backend not in ("local", "mcp"):
            raise ValueError("execution_backend: local или mcp")
        prompt = data.get("prompt", "")
        if not isinstance(prompt, str) or len(prompt) > 2000:
            raise ValueError("prompt должен содержать не более 2000 символов")
        with transaction.atomic():
            if not PhotoProject.objects.filter(pk=project_id).update(title=F("title")):
                return _error("PROJECT_NOT_FOUND", "Проект не найден", 404)
            project = PhotoProject.objects.get(pk=project_id)
            parent = get_object_or_404(ImageVersion, pk=data.get("base_version_id") or project.current_version_id,
                                       project=project)
            # Bound pending jobs per project. SQLite first write serializes enqueues.
            if project.runs.filter(status__in=ACTIVE, base_version__isnull=False).count() >= 4:
                return _error("QUEUE_FULL", "Не более 4 активных цепочек на проект", 409)
            run = EditRun.objects.create(project=project, base_version=parent, plan=plan, prompt=prompt, execution_backend=backend)
        return JsonResponse(_run_data(run), status=202)
    except (ValueError, TypeError, ValidationError) as exc:
        return _error("INVALID_PLAN", str(exc))


def run_detail(request, project_id, run_id):
    denied = _access_error(request)
    if denied is not None:
        return denied
    if request.method != "GET":
        return _error("METHOD_NOT_ALLOWED", "Требуется GET", 405)
    return JsonResponse(_run_data(get_object_or_404(EditRun, pk=run_id, project_id=project_id,
                                                   base_version__isnull=False)))


@csrf_exempt
def run_cancel(request, project_id, run_id):
    denied = _access_error(request)
    if denied is not None:
        return denied
    if request.method != "POST":
        return _error("METHOD_NOT_ALLOWED", "Требуется POST", 405)
    with transaction.atomic():
        query = EditRun.objects.filter(pk=run_id, project_id=project_id, base_version__isnull=False)
        changed = query.filter(status__in=ACTIVE).update(status=EditRun.Status.CANCELLED,
                                                        finished_at=timezone.now())
        run = get_object_or_404(query)
        if changed:
            run.steps.filter(status="running").update(status="cancelled")
    return JsonResponse(_run_data(run))
