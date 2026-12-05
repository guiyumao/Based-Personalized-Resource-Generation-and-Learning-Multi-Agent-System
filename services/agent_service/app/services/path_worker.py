"""Async coordinator worker: RabbitMQ consumer with a database sweep fallback.

The HTTP route only enqueues a coordination task and returns a task id. This
worker performs the (slow) model work in the background, so closing the page no
longer aborts generation or turns into a 500.
"""

from __future__ import annotations

import json
import logging
import time
import uuid
from datetime import datetime, timedelta

from fastapi import HTTPException
from sqlalchemy import or_

from common.config import get_settings
from common.db.session import SessionLocal
from common.models.learning import CoordinationTask, KnowledgeBuildTask
from common.models.operations import WorkerInstance
from common.schemas.agent import CoordinationRequest
from common.worker_heartbeat import WorkerHeartbeat
from services.agent_service.app.services.coordination_runner import run_coordination

LOGGER = logging.getLogger("path-worker")
QUEUE = "path_generation"
WORKER_ID = str(uuid.uuid4())
WORKER_HEARTBEAT_SECONDS = 5
WORKER_STALE_SECONDS = 45
# The sweep is the only delivery path when RabbitMQ is not running (the local
# Windows dev stack has no broker). The claim is a conditional UPDATE on
# status="QUEUED", so a broker message that arrives later cannot run the task a
# second time; waiting 25 s here used to add ~25 s of dead time to every
# generation before the worker even started.
STALE_QUEUED_SECONDS = 3
SWEEP_INTERVAL_SECONDS = 2


def _waiting_for_knowledge(exc: Exception) -> dict | None:
    if not isinstance(exc, HTTPException) or exc.status_code != 202:
        return None
    detail = exc.detail
    if not isinstance(detail, dict) or detail.get("code") != "PUBLIC_KNOWLEDGE_PROCESSING":
        return None
    task_id = detail.get("task_id")
    if type(task_id) is not int or task_id <= 0:
        return None
    return {
        "status": "WAITING_KNOWLEDGE",
        "result_json": {"knowledge_task_id": task_id},
        "error_code": "",
        "error_message": "",
        "completed_at": None,
    }


def execute_task(task_id: int) -> None:
    """Claim one queued task and run the coordinator workflow to completion."""

    with SessionLocal() as db:
        claimed = db.query(CoordinationTask).filter_by(id=task_id, status="QUEUED").update(
            {"status": "RUNNING", "started_at": datetime.utcnow(), "worker_id": WORKER_ID},
            synchronize_session=False,
        )
        db.commit()
        if not claimed:
            return
        task = db.get(CoordinationTask, task_id)

        try:
            payload = CoordinationRequest(**task.request_json)
            result = run_coordination(payload, db)
            data = result.model_dump() if hasattr(result, "model_dump") else dict(result)
        except Exception as exc:  # noqa: BLE001 - the failure is persisted for the UI
            db.rollback()
            outcome = _waiting_for_knowledge(exc)
            if outcome is None:
                LOGGER.exception("coordination_task_failed task_id=%s", task_id)
                outcome = {
                    "status": "FAILED",
                    "error_code": type(exc).__name__,
                    "error_message": "学习路径生成失败，请稍后重试。",
                }
        else:
            outcome = {"status": "SUCCEEDED", "result_json": data, "error_code": "", "error_message": ""}

        outcome.setdefault("completed_at", datetime.utcnow())
        changed = db.query(CoordinationTask).filter_by(
            id=task_id, status="RUNNING", worker_id=WORKER_ID
        ).update(outcome, synchronize_session=False)
        db.commit()
        if changed:
            LOGGER.info("coordination_task_finished task_id=%s status=%s", task_id, outcome["status"])
        else:
            LOGGER.warning("coordination_task_result_discarded task_id=%s", task_id)


def fail_interrupted_tasks() -> int:
    """End abandoned runs without replaying possible model calls or writes."""

    now = datetime.utcnow()
    cutoff = now - timedelta(seconds=WORKER_STALE_SECONDS)
    with SessionLocal() as db:
        live_worker = db.query(WorkerInstance.id).filter(
            WorkerInstance.id == CoordinationTask.worker_id,
            WorkerInstance.kind == "path",
            WorkerInstance.status == "RUNNING",
            WorkerInstance.heartbeat_at >= cutoff,
        ).exists()
        changed = db.query(CoordinationTask).filter(
            CoordinationTask.status == "RUNNING",
            or_(CoordinationTask.started_at.is_(None), CoordinationTask.started_at < cutoff),
            ~live_worker,
        ).update(
            {
                "status": "FAILED",
                "error_code": "WORKER_INTERRUPTED",
                "error_message": "学习路径任务执行中断。请先查看已有成果，再决定是否重新生成。",
                "completed_at": now,
            },
            synchronize_session=False,
        )
        db.commit()
    if changed:
        LOGGER.warning("coordination_tasks_interrupted count=%s", changed)
    return changed


def resume_knowledge_waiters() -> None:
    """Resume the same request once its durable knowledge dependency finishes."""
    with SessionLocal() as db:
        rows = (
            db.query(CoordinationTask.id, KnowledgeBuildTask.status)
            .outerjoin(
                KnowledgeBuildTask,
                CoordinationTask.result_json["knowledge_task_id"].as_integer() == KnowledgeBuildTask.id,
            )
            .filter(
                CoordinationTask.status == "WAITING_KNOWLEDGE",
                or_(
                    KnowledgeBuildTask.status.in_(("COMPLETED", "FAILED", "CANCELLED")),
                    KnowledgeBuildTask.id.is_(None),
                ),
            )
            .order_by(CoordinationTask.id)
            .limit(25)
            .all()
        )
        for task_id, status in rows:
            if status == "COMPLETED":
                outcome = {"status": "QUEUED", "result_json": {}, "worker_id": "", "started_at": None}
            else:
                outcome = {
                    "status": "FAILED",
                    "result_json": {},
                    "error_code": "KNOWLEDGE_BUILD_UNAVAILABLE",
                    "error_message": "公共知识建设未完成，请稍后重新生成。",
                    "completed_at": datetime.utcnow(),
                }
            db.query(CoordinationTask).filter_by(id=task_id, status="WAITING_KNOWLEDGE").update(
                outcome, synchronize_session=False
            )
        db.commit()


def sweep_stale() -> int:
    """Pick up queued tasks whose broker message was lost or never published."""

    fail_interrupted_tasks()
    resume_knowledge_waiters()
    cutoff = datetime.utcnow() - timedelta(seconds=STALE_QUEUED_SECONDS)
    with SessionLocal() as db:
        rows = (
            db.query(CoordinationTask.id)
            .filter(
                CoordinationTask.status == "QUEUED",
                or_(CoordinationTask.created_at.is_(None), CoordinationTask.created_at <= cutoff),
            )
            .order_by(CoordinationTask.id.asc())
            .limit(3)
            .all()
        )
    for (task_id,) in rows:
        execute_task(task_id)
    return len(rows)


def consume_forever() -> None:
    settings = get_settings()
    if not settings.rabbitmq_url:
        LOGGER.warning("rabbitmq_url_missing; running in database-sweep-only mode")
        while True:
            sweep_stale()
            time.sleep(SWEEP_INTERVAL_SECONDS)

    import pika

    parameters = pika.URLParameters(settings.rabbitmq_url)
    parameters.connection_attempts = 1
    parameters.socket_timeout = 5
    parameters.stack_timeout = 10
    while True:
        connection = None
        try:
            connection = pika.BlockingConnection(parameters)
            channel = connection.channel()
            channel.queue_declare(queue=QUEUE, durable=True)
            channel.basic_qos(prefetch_count=1)

            def on_message(_channel, method, _properties, body) -> None:
                try:
                    payload = json.loads(body.decode("utf-8"))
                    execute_task(int(payload["task_id"]))
                except Exception:
                    LOGGER.exception("coordination_message_failed")
                finally:
                    _channel.basic_ack(method.delivery_tag)

            channel.basic_consume(queue=QUEUE, on_message_callback=on_message, auto_ack=False)
            LOGGER.info("path_worker_started queue=%s worker=%s", QUEUE, WORKER_ID)
            while True:
                connection.process_data_events(time_limit=3)
                sweep_stale()
        except Exception:
            LOGGER.exception("path_worker_connection_lost; retrying in %ss", SWEEP_INTERVAL_SECONDS)
        finally:
            if connection is not None and connection.is_open:
                try:
                    connection.close()
                except (pika.exceptions.AMQPError, OSError):
                    LOGGER.warning("path_worker_connection_close_failed", exc_info=True)

        sweep_stale()
        time.sleep(SWEEP_INTERVAL_SECONDS)


def main() -> None:
    global WORKER_ID
    logging.basicConfig(level=logging.INFO, format="%(asctime)s | %(name)s | %(levelname)s | %(message)s")
    with WorkerHeartbeat("path", ["coordination"], interval=WORKER_HEARTBEAT_SECONDS) as heartbeat:
        WORKER_ID = heartbeat.id
        sweep_stale()
        consume_forever()


if __name__ == "__main__":
    main()
