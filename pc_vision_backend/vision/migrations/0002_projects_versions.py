# S20: image projects, immutable assets/versions, AI-run placeholders.
import uuid
from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("vision", "0001_batch_queue")]
    operations = [
        migrations.CreateModel(
            name="PhotoProject",
            fields=[
                ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
                ("title", models.CharField(max_length=120)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("updated_at", models.DateTimeField(auto_now=True)),
            ],
            options={"ordering": ["-updated_at"]},
        ),
        migrations.CreateModel(
            name="ImageAsset",
            fields=[
                ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
                ("role", models.CharField(max_length=10, choices=[("original", "Оригинал"), ("result", "Результат")])),
                ("file", models.FileField(upload_to="")),
                ("sha256", models.CharField(max_length=64)),
                ("content_type", models.CharField(max_length=20)),
                ("width", models.PositiveIntegerField()),
                ("height", models.PositiveIntegerField()),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("project", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="assets", to="vision.photoproject")),
            ],
        ),
        migrations.CreateModel(
            name="ImageVersion",
            fields=[
                ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
                ("method_id", models.CharField(max_length=80, default="import")),
                ("parameters", models.JSONField(default=dict)),
                ("duration_ms", models.PositiveIntegerField(default=0)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("asset", models.OneToOneField(on_delete=django.db.models.deletion.PROTECT, related_name="version", to="vision.imageasset")),
                ("parent", models.ForeignKey(null=True, blank=True, on_delete=django.db.models.deletion.PROTECT, related_name="children", to="vision.imageversion")),
                ("project", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="versions", to="vision.photoproject")),
            ],
            options={"ordering": ["created_at", "id"]},
        ),
        migrations.AddField(
            model_name="photoproject", name="current_version",
            field=models.ForeignKey(null=True, blank=True, on_delete=django.db.models.deletion.SET_NULL,
                                    related_name="active_in_projects", to="vision.imageversion"),
        ),
        migrations.CreateModel(
            name="EditRun",
            fields=[
                ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
                ("prompt", models.TextField(blank=True)),
                ("status", models.CharField(max_length=10, choices=[("planned", "Запланирован"), ("running", "Выполняется"), ("done", "Завершён"), ("failed", "Ошибка")], default="planned")),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("finished_at", models.DateTimeField(null=True, blank=True)),
                ("project", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="runs", to="vision.photoproject")),
            ],
        ),
        migrations.CreateModel(
            name="EditStep",
            fields=[
                ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
                ("position", models.PositiveSmallIntegerField()),
                ("method_id", models.CharField(max_length=80)),
                ("parameters", models.JSONField(default=dict)),
                ("status", models.CharField(max_length=10, default="planned")),
                ("run", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="steps", to="vision.editrun")),
                ("input_version", models.ForeignKey(on_delete=django.db.models.deletion.PROTECT, related_name="input_steps", to="vision.imageversion")),
                ("output_version", models.ForeignKey(null=True, blank=True, on_delete=django.db.models.deletion.PROTECT, related_name="output_steps", to="vision.imageversion")),
            ],
            options={"ordering": ["position"]},
        ),
        migrations.AddConstraint(model_name="editstep", constraint=models.UniqueConstraint(fields=("run", "position"), name="pcvision_edit_step_position")),
        migrations.CreateModel(
            name="VersionEvaluation",
            fields=[
                ("id", models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False, serialize=False)),
                ("metrics", models.JSONField(default=dict)),
                ("notes", models.CharField(max_length=500, blank=True)),
                ("created_at", models.DateTimeField(auto_now_add=True)),
                ("version", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="evaluations", to="vision.imageversion")),
            ],
        ),
    ]
