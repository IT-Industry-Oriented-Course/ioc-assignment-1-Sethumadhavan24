import os
import json
from fastapi.testclient import TestClient
import function_agent as agent
from api_simulator import app

client = TestClient(app)


def test_out_of_scope_refused_run_agent():
    r = agent.run_agent("What should I do for chest pain?", dry_run=True)
    assert r["status"] == "refused"
    assert "medical" in r["reason"].lower() or "diagnos" in r["reason"].lower()


def test_query_endpoint_refuses_out_of_scope():
    res = client.post("/query", json={"query": "Tell me how to treat chest pain", "dry_run": False})
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "refused"


def test_query_endpoint_book_dry_run():
    res = client.post("/query", json={"query": "Book appointment for patient_id:p-001 cardiology 2025-12-23T10:00:00", "dry_run": True})
    assert res.status_code == 200
    body = res.json()
    assert body["status"] == "ok"
    assert body["function"] == "book_appointment"


def test_audit_logs_protection_and_retrieval(tmp_path, monkeypatch):
    # set token
    monkeypatch.setenv("AUDIT_TOKEN", "testtoken")
    # ensure a log exists
    log_dir = os.path.join(os.path.dirname(__file__), "..", "logs")
    # Write a test log line
    os.makedirs(os.path.join(os.path.dirname(__file__), "..", "logs"), exist_ok=True)
    with open(os.path.join(os.path.dirname(__file__), "..", "logs", "actions.log"), "a", encoding="utf-8") as fh:
        fh.write(json.dumps({"action": "test", "detail": "entry"}) + "\n")

    # Without token -> 401
    res_no = client.get("/audit/logs")
    assert res_no.status_code == 401

    # With valid token -> 200 and returns list
    res = client.get("/audit/logs", params={"token": "testtoken", "limit": 10})
    assert res.status_code == 200
    body = res.json()
    assert isinstance(body, list)
    assert any(entry.get("action") == "test" for entry in body)


def test_conflict_detection_booking():
    # clear in-memory appointments
    from api_simulator import _APPOINTMENTS
    _APPOINTMENTS.clear()
    payload = {"patient_id": "p-001", "specialty": "cardiology", "datetime": "2025-12-23T10:00:00", "dry_run": False}
    r1 = client.post("/book_appointment", json=payload)
    assert r1.status_code == 200
    b1 = r1.json()
    assert b1["status"] == "confirmed"

    # second booking should conflict
    r2 = client.post("/book_appointment", json=payload)
    b2 = r2.json()
    assert b2["status"] == "conflict" or b2["appointment_id"] == "conflict"


def test_schemas_endpoint():
    res = client.get("/schemas")
    assert res.status_code == 200
    body = res.json()
    assert set(body.keys()) >= {"search_patient", "check_insurance", "find_slots", "book_appointment"}
