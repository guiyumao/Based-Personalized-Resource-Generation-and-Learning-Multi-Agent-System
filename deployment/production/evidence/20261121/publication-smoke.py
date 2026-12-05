"""Run only against a local, disposable stack after seeding its fetch fixture."""
import json
import sys
import time
from pathlib import Path

from smoke import req, settings


task_id = int(sys.argv[1])
admin = req("/api/user/users/login", payload={
    "username": settings["DEFAULT_ADMIN_USERNAME"],
    "password": settings["DEFAULT_ADMIN_PASSWORD"],
})
token = admin["access_token"]
root = "/api/agent/knowledge-base"
candidate = req(root + "/candidates", 201, token=token, payload={
    "source_task_id": task_id, "subject": "pgvector_release_probe",
    "knowledge_point": "TCP retransmission timeout",
})
path = root + f"/candidates/{candidate['id']}"
req(path, token=token, method="PATCH", payload={
    "license_name": "CC0-1.0",
    "license_evidence_url": "https://creativecommons.org/publicdomain/zero/1.0/",
    "publication_allowed": True,
})
req(path + "/submit", token=token, method="POST")
req(path + "/review", token=token, payload={"decision": "APPROVE", "notes": "Own synthetic fixture"})

def wait_completed(id):
    deadline = time.monotonic() + 140
    while time.monotonic() < deadline:
        task = req(root + f"/tasks/{id}", token=token)
        if task["status"] == "COMPLETED":
            return task["result"]
        if task["status"] in {"FAILED", "CANCELLED", "TIMED_OUT", "REJECTED"}:
            raise AssertionError(task)
        time.sleep(1)
    raise TimeoutError("Knowledge task timed out")

published = req(path + "/publish-task", 202, token=token,
                payload={"client_request_id": "pgvector-publication-worker"})
result = wait_completed(published["id"])
assert result["retrieval_matches"] >= 1 and result["version_id"] > 0, result
again = req(path + "/publish-task", 202, token=token,
            payload={"client_request_id": "pgvector-publication-worker"})
assert again["id"] == published["id"]
print("PASS Worker publication verified indexed retrieval and idempotent task replay")
retracted = req(path + "/withdraw", token=token, method="POST")
assert retracted["status"] == "WITHDRAWN"
wait_completed(retracted["cleanup_task"]["id"])
Path(__file__).with_name("publication-state.json").write_text(
    json.dumps({"version_id": result["version_id"], "candidate_id": candidate["id"]}), encoding="utf-8",
)
print("PASS withdrawal and Worker reconciliation")

