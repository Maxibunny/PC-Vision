from django.db import migrations, models
import django.db.models.deletion


class Migration(migrations.Migration):
    dependencies = [("vision", "0002_projects_versions")]
    operations = [
        migrations.AddField(model_name="editrun", name="base_version", field=models.ForeignKey(
            null=True, blank=True, on_delete=django.db.models.deletion.PROTECT,
            related_name="base_runs", to="vision.imageversion")),
        migrations.AddField(model_name="editrun", name="plan", field=models.JSONField(default=list)),
        migrations.AddField(model_name="editrun", name="error", field=models.CharField(max_length=240, blank=True)),
        migrations.AddField(model_name="editrun", name="activated", field=models.BooleanField(default=False)),
        migrations.AlterField(model_name="editrun", name="status", field=models.CharField(max_length=10,
            choices=[("planned", "Запланирован"), ("running", "Выполняется"), ("done", "Завершён"),
                     ("failed", "Ошибка"), ("cancelled", "Отменён")], default="planned")),
    ]
