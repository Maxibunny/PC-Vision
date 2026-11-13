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
