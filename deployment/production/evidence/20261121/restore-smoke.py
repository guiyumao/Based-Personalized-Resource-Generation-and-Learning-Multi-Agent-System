"""Run only against a disposable stack using the companion smoke.py fixture."""
import json
import sys
from hashlib import sha256
from pathlib import Path

import smoke

here = Path(__file__).resolve().parent
state = here / ".restore-fixture.json"

if sys.argv[1] == "seed":
    data = smoke.main()
    state.write_text(json.dumps({
        "accounts": data["accounts"],
        "password": data["password"],
        "download": data["download"],
        "sha256": sha256(data["body"]).hexdigest(),
    }), encoding="utf-8")
elif sys.argv[1] == "verify":
    req = smoke.req
    fixture = json.loads(state.read_text(encoding="utf-8"))
    tokens = [
        req("/api/user/users/login", payload={
            "username": account, "password": fixture["password"],
        })["access_token"]
        for account in fixture["accounts"]
    ]
    for token in tokens[:2]:
        assert sha256(req(fixture["download"], token=token)).hexdigest() == fixture["sha256"]
    req(fixture["download"], 403, token=tokens[2])
    req(fixture["download"], 401)
    print("PASS restored credentials, original attachment hash, and access controls")
else:
    raise SystemExit("Usage: restore-smoke.py seed|verify")
