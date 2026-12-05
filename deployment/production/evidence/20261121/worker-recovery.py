"""Run only inside the isolated Compose smoke project's application container."""
import os
import subprocess
import sys
import time
from contextlib import contextmanager
from datetime import datetime, timedelta

from common.db.session import SessionLocal
from common.messaging.rabbitmq import RabbitMQPublisher
from common.models.learning import AssistantTask, ChatMessage, ChatSession, CoordinationTask, User
from common.models.operations import WorkerInstance

with SessionLocal() as db:
    assert db.query(User).count() == 0, "Run against a fresh smoke database"
    user = User(username="worker_recovery_smoke", password_hash="unused", role="student")
    db.add(user)
    db.flush()
    chat = ChatSession(user_id=user.id, title="Recovery smoke", subject="test")
    db.add(chat)
    db.flush()
    assistant = AssistantTask(
        user_id=user.id, session_id=chat.id, client_request_id="worker-crash-smoke",
        task_type="profile", status="PENDING", request_json={}, result_json={},
    )
    db.add(assistant)
    user_id, chat_id = user.id, chat.id
    db.flush()
    assistant_id = assistant.id
    db.commit()


@contextmanager
def child(*args):
    process = subprocess.Popen([sys.executable, *args], env=dict(os.environ, ASSISTANT_SAFE_RETRY_BACKOFF_SECONDS="0"))
    try:
        yield process
    finally:
        if process.poll() is None:
            process.kill()
        process.wait(timeout=10)


def wait_for(process, read, label):
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        if process.poll() is not None:
            raise AssertionError(f"Worker exited ({process.returncode}) while waiting for {label}")
        with SessionLocal() as db:
            value = read(db)
        if value:
            return value
        time.sleep(0.25)
    raise AssertionError(f"Timed out waiting for {label}")


def queue_path(intent, publish=True):
    with SessionLocal() as db:
        task = CoordinationTask(user_id=user_id, request_json={"user_id": user_id, "intent": intent})
        db.add(task)
        db.flush()
        task_id = task.id
        db.commit()
    if publish:
        RabbitMQPublisher().publish("path_generation", {"task_id": task_id})
    return task_id


blocked_runner = """
import time
from services.agent_service.app.services import path_worker
def block(*args):
    time.sleep(120)
    raise AssertionError("crash injection did not run")
path_worker.run_coordination = block
path_worker.sweep_stale = lambda: 0
path_worker.main()
"""
with child("-c", blocked_runner) as process:
    path_id = queue_path("interrupted")
    def get_owner(db):
        task = db.get(CoordinationTask, path_id)
        return task.worker_id if task.status == "RUNNING" else None
    owner = wait_for(process, get_owner, "claim")
    with SessionLocal() as db:
        initial = db.get(WorkerInstance, owner).heartbeat_at
    wait_for(process, lambda db: db.get(WorkerInstance, owner).heartbeat_at > initial, "live heartbeat")
    process.kill()
    process.wait(timeout=10)
    assert process.returncode == -9

# Move the terminated worker's persisted times to the other side of the lease boundary.
with SessionLocal() as db:
    old = datetime.utcnow() - timedelta(minutes=2)
    task = db.get(CoordinationTask, path_id)
    assert task.status == "RUNNING" and task.worker_id == owner
    task.started_at = old
    db.get(WorkerInstance, owner).heartbeat_at = old
    db.commit()

replacement_runner = """
from services.agent_service.app.services import path_worker
def run(payload, db):
    if payload.intent != "new":
        raise AssertionError("interrupted task was replayed")
    return {"status": "success", "outputs": {}}
path_worker.run_coordination = run
path_worker.main()
"""
with child("-c", replacement_runner) as process:
    def interrupted(db):
        task = db.get(CoordinationTask, path_id)
        return task.status == "FAILED" and task.error_code == "WORKER_INTERRUPTED"
    wait_for(process, interrupted, "abandoned task terminal status")
    RabbitMQPublisher().publish("path_generation", {"task_id": path_id})
    new_id = queue_path("new", publish=False)
    wait_for(process, lambda db: db.get(CoordinationTask, new_id).status == "SUCCEEDED", "database fallback")
    with SessionLocal() as db:
        assert interrupted(db)
        assert db.get(CoordinationTask, path_id).result_json == {}
print("PASS path: broker claim, live heartbeat, SIGKILL, abandoned task ends without replay, database fallback commits")

blocked_assistant = """
import sys
import time
from services.agent_service.app.services import assistant_tasks
def block(*args):
    time.sleep(120)
    raise AssertionError("crash injection did not run")
assistant_tasks._profile_result = block
assistant_tasks.execute_task(int(sys.argv[1]))
"""
with child("-c", blocked_assistant, str(assistant_id)) as process:
    wait_for(process, lambda db: db.get(AssistantTask, assistant_id).status == "RUNNING", "assistant claim")
    process.kill()
    process.wait(timeout=10)
    assert process.returncode == -9
with SessionLocal() as db:
    task = db.get(AssistantTask, assistant_id)
    assert task.execution_attempt == 1
    task.heartbeat_at = datetime.utcnow() - timedelta(minutes=2)
    db.commit()
run = subprocess.run(
    [sys.executable, "-m", "services.agent_service.app.services.assistant_worker",
     "--once", "--skip-schema-bootstrap"],
    env=dict(os.environ, ASSISTANT_SAFE_RETRY_BACKOFF_SECONDS="0"),
    timeout=40,
    check=True,
)
with SessionLocal() as db:
    task = db.get(AssistantTask, assistant_id)
    assert (task.status, task.execution_attempt) == ("SUCCEEDED", 2)
    assert db.query(ChatMessage).filter_by(session_id=chat_id, role="assistant").count() == 1
print("PASS assistant: SIGKILL, read-only task succeeds on attempt two, one assistant message")

