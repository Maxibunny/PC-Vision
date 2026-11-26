"""Durable S11 batch queue. The only local store is SQLite + MEDIA_ROOT."""
import uuid
from django.db import models


class BatchJob(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    method_id = models.CharField(max_length=80)
    parameters = models.JSONField(default=dict)
    cancel_requested = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]


class BatchTask(models.Model):
    class Status(models.TextChoices):
        QUEUED = "queued", "В очереди"
        RUNNING = "running", "В работе"
        SAVED = "saved", "Готово"
        FAILED = "failed", "Ошибка"
        CANCELLED = "cancelled", "Отменено"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    job = models.ForeignKey(BatchJob, related_name="tasks", on_delete=models.CASCADE)
    position = models.PositiveSmallIntegerField()
    original_name = models.CharField(max_length=120)
    source = models.FileField(upload_to="batches/sources/%Y/%m/%d")
    result = models.FileField(upload_to="batches/results/%Y/%m/%d", blank=True)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.QUEUED, db_index=True)
    error = models.CharField(max_length=220, blank=True)
    duration_ms = models.PositiveIntegerField(null=True, blank=True)
    started_at = models.DateTimeField(null=True, blank=True)
    finished_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["position"]
        constraints = [models.UniqueConstraint(fields=["job", "position"], name="pcvision_job_task_position")]


# S20: immutable project/version DAG. File bytes live only under private MEDIA_ROOT.
class PhotoProject(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    title = models.CharField(max_length=120)
    current_version = models.ForeignKey(
        "ImageVersion", null=True, blank=True, on_delete=models.SET_NULL,
        related_name="active_in_projects",
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-updated_at"]


class ImageAsset(models.Model):
    class Role(models.TextChoices):
        ORIGINAL = "original", "Оригинал"
        RESULT = "result", "Результат"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(PhotoProject, on_delete=models.CASCADE, related_name="assets")
    role = models.CharField(max_length=10, choices=Role.choices)
    file = models.FileField(upload_to="")
    sha256 = models.CharField(max_length=64)
    content_type = models.CharField(max_length=20)
    width = models.PositiveIntegerField()
    height = models.PositiveIntegerField()
    created_at = models.DateTimeField(auto_now_add=True)


class ImageVersion(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(PhotoProject, on_delete=models.CASCADE, related_name="versions")
    asset = models.OneToOneField(ImageAsset, on_delete=models.PROTECT, related_name="version")
    parent = models.ForeignKey("self", null=True, blank=True, on_delete=models.PROTECT, related_name="children")
    method_id = models.CharField(max_length=80, default="import")
    parameters = models.JSONField(default=dict)
    duration_ms = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["created_at", "id"]


class EditRun(models.Model):
    class Status(models.TextChoices):
        PLANNED = "planned", "Запланирован"
        RUNNING = "running", "Выполняется"
        DONE = "done", "Завершён"
        FAILED = "failed", "Ошибка"
        CANCELLED = "cancelled", "Отменён"

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    project = models.ForeignKey(PhotoProject, on_delete=models.CASCADE, related_name="runs")
    prompt = models.TextField(blank=True)
    base_version = models.ForeignKey(ImageVersion, null=True, blank=True, on_delete=models.PROTECT,
                                     related_name="base_runs")
    plan = models.JSONField(default=list)
    execution_backend = models.CharField(max_length=8, choices=[("local", "Local"), ("mcp", "MCP")], default="local")
    error = models.CharField(max_length=240, blank=True)
    activated = models.BooleanField(default=False)
    status = models.CharField(max_length=10, choices=Status.choices, default=Status.PLANNED)
    created_at = models.DateTimeField(auto_now_add=True)
    finished_at = models.DateTimeField(null=True, blank=True)


class EditStep(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    run = models.ForeignKey(EditRun, on_delete=models.CASCADE, related_name="steps")
    position = models.PositiveSmallIntegerField()
    method_id = models.CharField(max_length=80)
    parameters = models.JSONField(default=dict)
    input_version = models.ForeignKey(ImageVersion, on_delete=models.PROTECT, related_name="input_steps")
    output_version = models.ForeignKey(ImageVersion, null=True, blank=True, on_delete=models.PROTECT,
                                      related_name="output_steps")
    status = models.CharField(max_length=10, default="planned")
    execution_trace = models.JSONField(default=dict)

    class Meta:
        ordering = ["position"]
        constraints = [models.UniqueConstraint(fields=["run", "position"], name="pcvision_edit_step_position")]


class VersionEvaluation(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    version = models.ForeignKey(ImageVersion, on_delete=models.CASCADE, related_name="evaluations")
    metrics = models.JSONField(default=dict)
    notes = models.CharField(max_length=500, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)
