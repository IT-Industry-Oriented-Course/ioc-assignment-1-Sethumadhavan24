from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
from typing import List
from schemas import Patient, InsuranceStatus, Appointment, Slot
import os

app = FastAPI(title="Clinical LLM Agent - Simulator")

# Serve UI at /ui
UI_PATH = os.path.join(os.path.dirname(__file__), 'static', 'ui.html')
@app.get('/ui', response_class=HTMLResponse)
def ui():
    try:
        with open(UI_PATH, 'r', encoding='utf-8') as fh:
            return HTMLResponse(content=fh.read())
    except FileNotFoundError:
        raise HTTPException(status_code=404, detail='UI not found. Ensure static/ui.html exists')

# Simple in-memory 'database' for the simulator
_PATIENTS = [
    {"patient_id": "p-001", "name": "Ravi Kumar", "dob": "1975-01-15"},
    {"patient_id": "p-002", "name": "Alice Smith", "dob": "1983-08-30"}
]

_SLOTS = [
    {"start": "2025-12-22T09:00:00", "end": "2025-12-22T09:30:00", "resource_id": "slot-001", "specialty": "cardiology"},
    {"start": "2025-12-23T10:00:00", "end": "2025-12-23T10:30:00", "resource_id": "slot-002", "specialty": "cardiology"},
    {"start": "2025-12-23T11:00:00", "end": "2025-12-23T11:30:00", "resource_id": "slot-003", "specialty": "general"}
]

class SearchRequest(BaseModel):
    name: str = None
    patient_id: str = None

class CheckInsuranceRequest(BaseModel):
    patient_id: str

class FindSlotsRequest(BaseModel):
    specialty: str
    start_date: str = None
    end_date: str = None

class BookRequest(BaseModel):
    patient_id: str
    specialty: str
    datetime: str
    dry_run: bool = False

@app.post("/search_patient", response_model=List[Patient])
def search_patient(req: SearchRequest):
    results = []
    for p in _PATIENTS:
        if req.patient_id and p["patient_id"] == req.patient_id:
            results.append(p)
        elif req.name and req.name.lower() in p["name"].lower():
            results.append(p)
    return results

@app.post("/check_insurance", response_model=InsuranceStatus)
def check_insurance(req: CheckInsuranceRequest):
    # deterministic mock: patient p-001 eligible with provider "MockHealth"
    if req.patient_id == "p-001":
        return {"patient_id": "p-001", "eligible": True, "provider": "MockHealth", "details": {"plan": "Gold"}}
    elif req.patient_id == "p-002":
        return {"patient_id": "p-002", "eligible": False, "provider": "MockHealth", "details": {"reason": "inactive"}}
    else:
        raise HTTPException(status_code=404, detail="Patient not found")

@app.post("/find_slots", response_model=List[Slot])
def find_slots(req: FindSlotsRequest):
    results = [s for s in _SLOTS if s["specialty"] == req.specialty]
    return results

# In-memory appointments to demonstrate conflict detection
_APPOINTMENTS = []

@app.post("/book_appointment", response_model=Appointment)
def book_appointment(req: BookRequest):
    # extra feature: conflict detection for same patient & datetime
    conflicts = [a for a in _APPOINTMENTS if a.get("patient_id") == req.patient_id and a.get("datetime") == req.datetime]
    if conflicts:
        # return a conflict object; do not create appointment
        return {"appointment_id": "conflict", "patient_id": req.patient_id, "specialty": req.specialty, "datetime": req.datetime, "status": "conflict"}

    if req.dry_run:
        return {"appointment_id": "dry-run-appointment", "patient_id": req.patient_id, "specialty": req.specialty, "datetime": req.datetime, "status": "pending"}

    appt_id = f"appt-{req.patient_id}-{req.datetime.replace(':','')}"
    appt = {"appointment_id": appt_id, "patient_id": req.patient_id, "specialty": req.specialty, "datetime": req.datetime, "status": "confirmed"}
    _APPOINTMENTS.append(appt)
    return appt


# HTTP endpoint to accept natural-language queries and call the agent
from function_agent import run_agent as run_agent_func, audit_log as audit_log_func
import os, json

class QueryRequest(BaseModel):
    query: str
    dry_run: bool = False

@app.post("/query")
def query_agent(req: QueryRequest):
    # Prefer local deterministic dispatch to keep behavior deterministic in CI and tests
    def local_dispatch(query: str, dry_run: bool):
        q = query.lower()
        # out-of-scope safety check
        forbidden = ["diagnos", "treat", "life-threatening", "advice", "prescribe", "should i", "what should", "what to do"]
        if any(f in q for f in forbidden):
            return {"status": "refused", "reason": "Request appears to ask for medical advice or diagnosis"}
        # map intents
        if "insurance" in q or "eligible" in q:
            # require patient_id
            if "patient_id:" not in query:
                return {"status": "refused", "reason": "Insurance checks require explicit patient_id for safety"}
            # extract patient_id
            parts = query.split()
            pid = None
            for p in parts:
                if p.startswith("patient_id:"):
                    pid = p.split(":", 1)[1]
            if not pid:
                return {"status": "refused", "reason": "Cannot determine patient_id"}
            return {"status": "ok", "function": "check_insurance", "result": check_insurance(CheckInsuranceRequest(patient_id=pid))}
        if any(w in q for w in ["schedule", "book", "appointment", "follow-up", "followup"]):
            # booking: require patient_id, specialty, datetime
            if "patient_id:" not in query:
                return {"status": "refused", "reason": "Booking requires explicit patient_id in the query (e.g., 'patient_id: p-001')"}
            parts = query.split()
            patient_id = None
            datetime_str = None
            specialty = None
            for p in parts:
                if p.startswith("patient_id:"):
                    patient_id = p.split(":", 1)[1]
                if p.lower() in ["cardiology", "general"]:
                    specialty = p.lower()
                if "T" in p and ":" in p:
                    datetime_str = p
            if not (patient_id and specialty and datetime_str):
                return {"status": "refused", "reason": "Booking requires explicit patient_id, specialty and datetime (ISO)"}
            result = book_appointment(BookRequest(patient_id=patient_id, specialty=specialty, datetime=datetime_str, dry_run=req.dry_run))
            return {"status": "ok", "function": "book_appointment", "result": result}
        if "slot" in q or "slots" in q or "availability" in q:
            # need specialty
            specialty = None
            for s in ["cardiology", "general", "dermatology"]:
                if s in q:
                    specialty = s
            if not specialty:
                return {"status": "refused", "reason": "Please specify specialty to find slots"}
            slots = find_slots(FindSlotsRequest(specialty=specialty))
            return {"status": "ok", "function": "find_slots", "result": slots}
        if "search" in q or "patient" in q:
            # try to extract name
            tokens = query.split()
            name = None
            for i, t in enumerate(tokens):
                if t.lower() in ["for", "patient"] and i + 1 < len(tokens):
                    name = tokens[i + 1]
            results = search_patient(SearchRequest(name=name) if name else SearchRequest())
            return {"status": "ok", "function": "search_patient", "result": results}
        return {"status": "refused", "reason": "Could not determine a supported action for the request"}

    result = local_dispatch(req.query, req.dry_run)
    # log the incoming query for traceability
    audit_log_func({"action": "query", "query": req.query, "dry_run": req.dry_run, "result_summary": {"status": result.get("status")}})
    return result


# Audit export endpoint protected by AUDIT_TOKEN env var
@app.get("/audit/logs")
def get_audit_logs(token: str = None, limit: int = 100):
    # Check AUDIT_TOKEN at call time so CI/tests can set it via env
    audit_token = os.environ.get("AUDIT_TOKEN")
    if audit_token:
        if token != audit_token:
            raise HTTPException(status_code=401, detail="Unauthorized")
    try:
        with open("logs/actions.log", "r", encoding="utf-8") as fh:
            lines = fh.read().strip().splitlines()
            selected = lines[-limit:]
            return [json.loads(l) for l in selected if l.strip()]
    except FileNotFoundError:
        return []


# Expose JSON schemas for function parameters to support function-calling integrations
from schemas import json_schema_for_model, SearchRequest, CheckInsuranceRequest, FindSlotsRequest, BookRequest

@app.get("/schemas")
def get_schemas():
    return {
        "search_patient": json_schema_for_model(SearchRequest),
        "check_insurance": json_schema_for_model(CheckInsuranceRequest),
        "find_slots": json_schema_for_model(FindSlotsRequest),
        "book_appointment": json_schema_for_model(BookRequest),
    }


