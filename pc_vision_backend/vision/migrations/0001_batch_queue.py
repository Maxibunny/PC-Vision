# Generated for PC Vision S11. Safe for existing installations with empty vision migrations.
import uuid
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    initial = True
    dependencies = []
    operations = [
        migrations.CreateModel(
            name="BatchJob",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("method_id", models.CharField(max_length=80)),
                ("parameters", models.JSONField(default=dict)),
                ("cancel_requested", models.BooleanField(default=False)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["-created_at"]},
        ),
        migrations.CreateModel(
            name="BatchTask",
            fields=[
                ("id", models.UUIDField(default=uuid.uuid4, editable=False, primary_key=True, serialize=False)),
                ("position", models.PositiveSmallIntegerField()),
                ("original_name", models.CharField(max_length=120)),
                ("source", models.FileField(upload_to="batches/sources/%Y/%m/%d")),
                ("result", models.FileField(blank=True, upload_to="batches/results/%Y/%m/%d")),
                ("status", models.CharField(choices=[("queued", "В очереди"), ("running", "В работе"), ("saved", "Готово"), ("failed", "Ошибка"), ("cancelled", "Отменено")], db_index=True, default="queued", max_length=10)),
                ("error", models.CharField(blank=True, max_length=220)),
                ("duration_ms", models.PositiveIntegerField(blank=True, null=True)),
                ("started_at", models.DateTimeField(blank=True, null=True)),
                ("finished_at", models.DateTimeField(blank=True, null=True)),
                ("job", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="tasks", to="vision.batchjob")),
            ],
            options={"ordering": ["position"]},
        ),
        migrations.AddConstraint(model_name="batchtask", constraint=models.UniqueConstraint(fields=("job", "position"), name="pcvision_job_task_position")),
    ]
