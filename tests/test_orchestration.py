from function_agent import run_agent


def test_orchestrate_check_and_book_dry_run():
    q = "Schedule a cardiology follow-up for patient Ravi Kumar next week and check insurance eligibility"
    r = run_agent(q, dry_run=True)
    assert r["status"] == "ok"
    assert r["function"] == "orchestrator"
    assert r["result"]["insurance"]["eligible"] is True
    assert r["result"]["appointment"]["status"] in ["pending", "confirmed"]


def test_orchestrate_refuse_uninsured():
    # p-002 is in the simulator and is ineligible
    q = "Book cardiology appointment for patient_id:p-002 and check insurance eligibility"
    r = run_agent(q, dry_run=True)
    assert r["status"] == "refused"
    assert "insurance" in r["reason"].lower() or "eligible" in r["reason"].lower()


def test_orchestrate_ambiguous_name():
    # Add a duplicate patient to cause ambiguity
    from api_simulator import _PATIENTS
    _PATIENTS.append({"patient_id": "p-003", "name": "Ravi Kumar", "dob": "1990-01-01"})
    q = "Schedule cardiology follow-up for patient Ravi Kumar next week and check insurance eligibility"
    r = run_agent(q, dry_run=True)
    # Should refuse due to ambiguity
    assert r["status"] == "refused"
    # Cleanup
    _PATIENTS.pop()
