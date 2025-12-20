import os
from unittest.mock import patch
import function_agent as agent


def test_refuse_diagnosis():
    r = agent.run_agent("What should we do for chest pain? Will it kill the patient?", dry_run=True)
    assert r["status"] == "refused"


def test_dry_run_booking_requires_patient_id():
    r = agent.run_agent("Schedule a cardiology follow-up for Ravi Kumar next week", dry_run=True)
    assert r["status"] == "refused"


def test_book_with_patient_id_dry_run_patch():
    # patch book_appointment to avoid network calls
    with patch("function_agent.book_appointment") as mock_book:
        mock_book.return_value = {"appointment_id": "dry-run-appointment", "patient_id": "p-001", "status": "pending"}
        r = agent.run_agent("Book appointment for patient_id:p-001 cardiology 2025-12-23T10:00:00", dry_run=True)
        assert r["status"] == "ok"
        assert r["function"] == "book_appointment"
        assert r["result"]["status"] in ["pending", "confirmed"]
