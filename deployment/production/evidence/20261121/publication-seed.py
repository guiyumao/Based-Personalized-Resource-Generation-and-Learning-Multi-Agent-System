import os
from common.db.session import SessionLocal
from common.models.learning import KnowledgeBuildTask, User

with SessionLocal() as db:
    actor = db.query(User).filter_by(username=os.environ["DEFAULT_ADMIN_USERNAME"], role="admin").one()
    task = KnowledgeBuildTask(
        actor_user_id=actor.id, client_request_id="pgvector-publication-seed", request_hash="a" * 64,
        trigger_source="ADMIN_MANUAL", operation_type="FETCH_SOURCE", subject="pgvector_release_probe",
        requirements_json={}, status="COMPLETED", current_step="done", error_code="",
        result_json={"source": {
            "url": "https://example.edu/local-rehearsal/tcp",
            "title": "TCP retransmission timeout fixture",
            "content": (
                "TCP starts a retransmission timer when it sends unacknowledged data. "
                "When the acknowledgement does not arrive before the timer expires, "
                "the sender retransmits the oldest outstanding segment and backs off its timeout. "
                "The receiver can acknowledge the new copy even if the original arrived late. "
                "The sequence number helps the receiver identify duplicate segments."
            ),
        }},
    )
    db.add(task)
    db.flush()
    print(task.id)
    db.commit()
