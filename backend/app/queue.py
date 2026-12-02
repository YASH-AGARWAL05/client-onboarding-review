"""Redis-backed document jobs; the worker owns extraction and validation."""

import os

from redis import Redis
from rq import Queue


def enqueue_document(document_id: str) -> None:
    connection = Redis.from_url(os.getenv("REDIS_URL", "redis://localhost:6379/0"))
    Queue("documents", connection=connection).enqueue(
        "app.worker.process_document", document_id, job_timeout=120, result_ttl=3600,
    )
