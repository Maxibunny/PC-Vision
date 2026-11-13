"""Manual retention policy: delete old jobs and their private stored files."""
from datetime import timedelta
from django.core.management.base import BaseCommand
from django.utils import timezone
from vision.models import BatchJob


class Command(BaseCommand):
    help = "Delete completed S11 batch jobs older than N days and their files (manual operation)."

    def add_arguments(self, parser):
        parser.add_argument("--days", type=int, default=30)
        parser.add_argument("--dry-run", action="store_true")

    def handle(self, *args, **options):
        days = options["days"]
        if days < 1:
            raise ValueError("--days must be positive")
        old_jobs = BatchJob.objects.filter(created_at__lt=timezone.now()-timedelta(days=days))
        deleted = 0
        for job in old_jobs.iterator():
            if job.tasks.filter(status__in=["queued", "running"]).exists():
                continue
            if not options["dry_run"]:
                for task in job.tasks.all():
                    if task.source: task.source.delete(save=False)
                    if task.result: task.result.delete(save=False)
                job.delete()
            deleted += 1
        self.stdout.write(f"{'Would delete' if options['dry_run'] else 'Deleted'}: {deleted} jobs")
