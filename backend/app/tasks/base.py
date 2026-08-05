from celery import Task

from app.db import session_scope
from app.models import DeadLetter


class DeadLetterTask(Task):
    """Base task: after retries are exhausted, record the failure in the DLQ."""

    def on_failure(self, exc, task_id, args, kwargs, einfo):
        with session_scope() as session:
            session.add(
                DeadLetter(
                    task_name=self.name,
                    payload={"args": list(args), "kwargs": kwargs},
                    error=f"{type(exc).__name__}: {exc}",
                )
            )
