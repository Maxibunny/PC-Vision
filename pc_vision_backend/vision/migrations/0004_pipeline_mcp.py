from django.db import migrations, models


class Migration(migrations.Migration):
    dependencies = [("vision", "0003_pipeline_runs")]
    operations = [
        migrations.AddField(model_name="editrun", name="execution_backend", field=models.CharField(
            max_length=8, choices=[("local", "Local"), ("mcp", "MCP")], default="local")),
        migrations.AddField(model_name="editstep", name="execution_trace", field=models.JSONField(default=dict)),
    ]
