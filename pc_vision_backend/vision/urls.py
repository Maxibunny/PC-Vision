from django.urls import path
from .views import health, methods_catalog, process_image
from . import batch_views
from . import project_views, pipeline_views
from .ai import views as ai_views
from .ai import agent_views
from .ai import workflow_views
from .neural import views as neural_views

urlpatterns = [
    path("pipeline/health/", pipeline_views.pipeline_health),
    path("projects/", project_views.projects),
    path("projects/<uuid:project_id>/runs/", pipeline_views.runs),
    path("projects/<uuid:project_id>/runs/<uuid:run_id>/", pipeline_views.run_detail),
    path("projects/<uuid:project_id>/runs/<uuid:run_id>/cancel/", pipeline_views.run_cancel),
    path("projects/<uuid:project_id>/", project_views.project_detail),
    path("projects/<uuid:project_id>/apply/", project_views.project_apply),
    path("projects/<uuid:project_id>/activate/", project_views.project_activate),
    path("projects/<uuid:project_id>/versions/<uuid:version_id>/image/", project_views.project_image),
    path("ai/neural/status/", neural_views.neural_status),
    path("ai/neural/process/", neural_views.neural_process),
    path("ai/workflow/plan/", workflow_views.workflow_plan),
    path("ai/workflow/step/", workflow_views.workflow_step),
    path("ai/agent/plan/", agent_views.agent_plan),
    path("ai/agent/execute/", agent_views.agent_execute),
    path("ai/status/", ai_views.ai_status),
    path("ai/chat/", ai_views.ai_chat),
    path("batches/", batch_views.create),
    path("batches/<uuid:job_id>/", batch_views.detail),
    path("batches/<uuid:job_id>/cancel/", batch_views.cancel),
    path("batches/<uuid:job_id>/retry/", batch_views.retry),
    path("batches/<uuid:job_id>/download/", batch_views.download),
    path("health/", health),
    path("methods/", methods_catalog),
    path("process-image/", process_image),
]
