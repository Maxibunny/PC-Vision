"""Single-process persistent local queue worker (separate from runserver)."""
import time
from django.core.management.base import BaseCommand, CommandError
from django.db import OperationalError
from vision.pipeline_queue import process_next_pipeline
from vision.worker_heartbeat import worker_heartbeat
from vision.batch_queue import process_next_task, requeue_interrupted_tasks
from vision.worker_lock import WorkerAlreadyRunning, single_batch_worker


class Command(BaseCommand):
    help = "Process persistent PC Vision S11 jobs (run only one instance)."

    def add_arguments(self, parser):
        parser.add_argument("--once", action="store_true", help="Process all pending tasks, then exit")
        parser.add_argument("--poll", type=float, default=1.0, help="Polling interval, 0.2–30 seconds")

    def handle(self, *args, **options):
        interval = options["poll"]
        if not 0.2 <= interval <= 30:
            raise ValueError("--poll must be between 0.2 and 30 seconds")
        try:
            # Lock BEFORE resetting running tasks: a second worker must not
            # requeue work still being processed by the first process.
            with single_batch_worker(), worker_heartbeat():
                recovered = requeue_interrupted_tasks()
                self.stdout.write(f"PC Vision batch + pipeline worker started; recovered: {recovered}")
                try:
                    while True:
                        try:
                            # Alternate queues so neither can starve the other.
                            batch_work = process_next_task()
                            pipeline_work = process_next_pipeline()
                        except OperationalError as exc:
                            if "locked" not in str(exc).lower() or options["once"]:
                                raise
                            time.sleep(interval)
                            continue
                        if not (batch_work or pipeline_work):
                            if options["once"]:
                                break
                            time.sleep(interval)
                except KeyboardInterrupt:
                    self.stdout.write("Worker stopped. Running item will resume on next start.")
        except WorkerAlreadyRunning as exc:
            raise CommandError(str(exc)) from exc
