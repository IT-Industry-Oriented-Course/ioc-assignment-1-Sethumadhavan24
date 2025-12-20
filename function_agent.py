import os
import json
import logging
from datetime import datetime, timezone
from typing import Any, Dict, List

import requests
from pydantic import ValidationError

from schemas import (
    json_schema_for_model,
    SearchRequest,
    CheckInsuranceRequest,
    FindSlotsRequest,
    BookRequest,
    Patient,
    InsuranceStatus,
    Appointment,
)

# Configure logging for auditability
LOG_PATH = os.path.join(os.path.dirname(__file__), "logs", "actions.log")
os.makedirs(os.path.dirname(LOG_PATH), exist_ok=True)
logging.basicConfig(filename=LOG_PATH, level=logging.INFO, format="%(message)s")

API_BASE = os.environ.get("SIMULATOR_URL", "http://127.0.0.1:8000")

# Function metadata for function-calling style
FUNCTIONS = [
    {
        "name": "search_patient",
        "description": "Search for patient by name or patient_id. Returns list of patients.",
        "parameters": json_schema_for_model(SearchRequest),
    },
    {
        "name": "check_insurance",
        "description": "Check insurance eligibility for a patient.",
        "parameters": json_schema_for_model(CheckInsuranceRequest),
    },
    {
        "name": "find_slots",
        "description": "Find available appointment slots for a specialty.",
        "parameters": json_schema_for_model(FindSlotsRequest),
    },
    {
        "name": "book_appointment",
        "description": "Book an appointment for a patient with datetime and specialty.",
        "parameters": json_schema_for_model(BookRequest),
    },
]


# Deterministic wrappers with validation and logging

def audit_log(entry: Dict[str, Any]):
    entry["timestamp"] = datetime.now(timezone.utc).isoformat()
    logging.info(json.dumps(entry))


def search_patient(params: Dict[str, Any]) -> List[Dict[str, Any]]:
    try:
        validated = SearchRequest(**params)
    except ValidationError as e:
        raise ValueError(f"Invalid params for search_patient: {e}")
    # Prefer calling the local simulator in-process if available (avoids network in tests)
    try:
        from api_simulator import search_patient as local_search
        result = local_search(validated)
    except Exception:
        resp = requests.post(f"{API_BASE}/search_patient", json=validated.model_dump())
        resp.raise_for_status()
        result = resp.json()
    audit_log({"action": "search_patient", "params": validated.model_dump(), "result_count": len(result)})
    return result


def check_insurance(params: Dict[str, Any]) -> Dict[str, Any]:
    try:
        validated = CheckInsuranceRequest(**params)
    except ValidationError as e:
        raise ValueError(f"Invalid params for check_insurance: {e}")
    try:
        from api_simulator import check_insurance as local_check
        result = local_check(validated)
    except Exception:
        resp = requests.post(f"{API_BASE}/check_insurance", json=validated.model_dump())
        resp.raise_for_status()
        result = resp.json()
    audit_log({"action": "check_insurance", "params": validated.model_dump(), "result": result})
    return result


def find_slots(params: Dict[str, Any]) -> List[Dict[str, Any]]:
    try:
        validated = FindSlotsRequest(**params)
    except ValidationError as e:
        raise ValueError(f"Invalid params for find_slots: {e}")
    try:
        from api_simulator import find_slots as local_find
        result = local_find(validated)
    except Exception:
        resp = requests.post(f"{API_BASE}/find_slots", json=validated.model_dump())
        resp.raise_for_status()
        result = resp.json()
    audit_log({"action": "find_slots", "params": validated.model_dump(), "result_count": len(result)})
    return result


def book_appointment(params: Dict[str, Any]) -> Dict[str, Any]:
    try:
        validated = BookRequest(**params)
    except ValidationError as e:
        raise ValueError(f"Invalid params for book_appointment: {e}")
    try:
        from api_simulator import book_appointment as local_book
        result = local_book(validated)
    except Exception:
        resp = requests.post(f"{API_BASE}/book_appointment", json=validated.model_dump())
        resp.raise_for_status()
        result = resp.json()
    audit_log({"action": "book_appointment", "params": validated.model_dump(), "result": result})
    return result


# High-level orchestrator: uses OpenAI function-calling if available, else a deterministic fallback

OPENAI_KEY = os.environ.get("OPENAI_API_KEY")
HAS_OPENAI = OPENAI_KEY is not None


def refuse_action(reason: str) -> Dict[str, Any]:
    entry = {"action": "refuse", "reason": reason}
    audit_log(entry)
    return {"status": "refused", "reason": reason}


def run_agent(query: str, dry_run: bool = False) -> Dict[str, Any]:
    """Run the agent for the supported appointment/eligibility workflows only.

    This function strictly enforces the supported intents and returns structured
    JSON for all outcomes. Free-text answers are not returned; the agent refuses
    or returns structured results only.
    """
    lower = query.lower()

    # Reject explicit medical-advice/diagnosis requests
    forbidden_words = ["diagnos", "treat", "life-threatening", "advice", "prescribe", "rx", "medication"]
    if any(w in lower for w in forbidden_words):
        return refuse_action("Request appears to ask for medical advice or diagnosis")
    # Also catch advice-seeking patterns about symptoms (e.g., "what should I do for chest pain")
    advice_phrases = ["what should", "what to do", "should i", "should we", "am i going to die", "will it kill"]
    symptom_words = ["pain", "fever", "bleed", "chest", "shortness", "hurt", "kill", "symptom", "bleeding", "painful"]
    if any(phrase in lower for phrase in advice_phrases) and any(sym in lower for sym in symptom_words):
        return refuse_action("Request appears to ask for medical advice or diagnosis")

    # Allowed intents only
    allowed_intents = {"search_patient", "check_insurance", "find_slots", "book_appointment"}

    # If OpenAI API is available, use function-calling but validate the chosen function
    if HAS_OPENAI:
        try:
            import openai
            openai.api_key = OPENAI_KEY
            response = openai.ChatCompletion.create(
                model=os.environ.get("OPENAI_MODEL", "gpt-4o-mini"),
                messages=[{"role": "user", "content": query}],
                functions=FUNCTIONS,
                function_call="auto",
                temperature=0,
            )
            choice = response.choices[0]
            message = choice.message
            if message.get("function_call"):
                fname = message["function_call"]["name"]
                if fname not in allowed_intents:
                    return refuse_action(f"Function '{fname}' is not an allowed action")
                fargs = json.loads(message["function_call"].get("arguments", "{}"))
                # enforce dry_run param when booking
                if fname == "book_appointment":
                    fargs["dry_run"] = dry_run or fargs.get("dry_run", False)
                # Validate via pydantic (wrappers already do validation)
                result = globals()[fname](fargs)
                return {"status": "ok", "function": fname, "result": result}
            else:
                # Do not return free text; instead refuse to act without a function call
                return refuse_action("LLM did not produce a valid function call; no action taken")
        except Exception as e:
            audit_log({"action": "openai_error", "error": str(e)})
            return refuse_action("LLM integration failed")

    # Deterministic fallback intent mapping (safe and constrained)
    intent = None
    if "insurance" in lower or "eligible" in lower:
        intent = "check_insurance"
    elif any(w in lower for w in ["schedule", "book", "appointment", "follow-up", "followup"]):
        intent = "book_appointment"
    elif "slot" in lower or "slots" in lower or "availability" in lower:
        intent = "find_slots"
    elif "search" in lower or "patient" in lower:
        intent = "search_patient"

    if not intent:
        return refuse_action("Could not determine a supported action for the request")

    if intent not in allowed_intents:
        return refuse_action("Determined intent is not supported")

    # If the query contains multiple actionable intents (e.g., check insurance AND booking), run the orchestrator
    multi_action_keywords = ["and", "also", "plus"]
    wants_insurance = any(w in lower for w in ["insurance", "eligible", "eligibility"]) 
    wants_booking = any(w in lower for w in ["schedule", "book", "appointment", "follow-up", "followup"]) 
    if wants_insurance and wants_booking:
        return plan_and_execute(query, dry_run=dry_run)

    # Very simple param extraction (for single-action requests)
    try:
        if intent == "search_patient":
            # try to extract name (naive)
            tokens = query.split()
            name = None
            for i, t in enumerate(tokens):
                if t.lower() in ["for", "patient"] and i + 1 < len(tokens):
                    name = tokens[i + 1]
            params = {"name": name} if name else {}
            result = search_patient(params)
            return {"status": "ok", "function": "search_patient", "result": result}

        if intent == "check_insurance":
            # require explicit patient_id for deterministic behavior
            if "patient_id:" not in query:
                return refuse_action("Insurance checks require an explicit patient_id for safety")
            parts = query.split()
            pid = None
            for p in parts:
                if p.startswith("patient_id:"):
                    pid = p.split(":", 1)[1]
            if not pid:
                return refuse_action("Cannot determine patient_id")
            result = check_insurance({"patient_id": pid})
            return {"status": "ok", "function": "check_insurance", "result": result}

        if intent == "find_slots":
            # extract specialty
            specialty = None
            for s in ["cardiology", "general", "dermatology"]:
                if s in lower:
                    specialty = s
            if not specialty:
                return refuse_action("Please specify specialty to find slots")
            params = {"specialty": specialty}
            slots = find_slots(params)
            return {"status": "ok", "function": "find_slots", "result": slots}

        if intent == "book_appointment":
            # require patient_id, specialty, datetime
            # naive extraction: fail if not complete
            if "patient_id:" not in query:
                return refuse_action("Booking requires explicit patient_id in the query (e.g., 'patient_id: p-001')")
            parts = query.split()
            patient_id = None
            datetime_str = None
            specialty = None
            for i, p in enumerate(parts):
                if p.startswith("patient_id:"):
                    patient_id = p.split(":", 1)[1]
                if p.lower() in ["cardiology", "general"]:
                    specialty = p.lower()
                if "T" in p and ":" in p:
                    datetime_str = p
            if not (patient_id and specialty and datetime_str):
                return refuse_action("Booking requires explicit patient_id, specialty and datetime (ISO) when using fallback parser")
            params = {"patient_id": patient_id, "specialty": specialty, "datetime": datetime_str, "dry_run": dry_run}
            result = book_appointment(params)
            return {"status": "ok", "function": "book_appointment", "result": result}
    except Exception as e:
        return refuse_action(str(e))


# New: deterministic planner / orchestrator for multi-step workflows
def plan_and_execute(query: str, dry_run: bool = False) -> Dict[str, Any]:
    """Plan and execute multi-step workflow: search_patient -> check_insurance -> find_slots -> book_appointment

    Returns structured JSON with steps and final result. Refuses safely on ambiguous inputs.
    """
    lower = query.lower()

    # Extract patient identifier (patient_id: or name)
    patient_id = None
    if "patient_id:" in query:
        parts = query.split()
        for p in parts:
            if p.startswith("patient_id:"):
                patient_id = p.split(":", 1)[1]
    name = None
    if not patient_id:
        tokens = query.split()
        for i, t in enumerate(tokens):
            if t.lower() in ["for", "patient"] and i + 1 < len(tokens):
                name = tokens[i + 1]

    steps = []

    # Resolve patient
    if patient_id:
        steps.append({"step": "identify_patient", "by": "id", "value": patient_id})
    elif name:
        results = search_patient({"name": name})
        if len(results) == 0:
            return refuse_action("Could not find patient with given name")
        if len(results) > 1:
            return refuse_action("Multiple patients found; please specify patient_id for deterministic booking")
        patient_id = results[0]["patient_id"]
        steps.append({"step": "identify_patient", "by": "name", "value": results[0]})
    else:
        return refuse_action("No patient identifier found; please include patient_id or patient name")

    # Check insurance if requested
    wants_insurance = any(w in lower for w in ["insurance", "eligible", "eligibility"])
    insurance_result = None
    if wants_insurance:
        insurance_result = check_insurance({"patient_id": patient_id})
        steps.append({"step": "check_insurance", "result": insurance_result})
        if not insurance_result.get("eligible"):
            return {
                "status": "refused",
                "reason": "Patient insurance not eligible",
                "insurance": insurance_result,
            }

    # Check booking
    wants_booking = any(w in lower for w in ["schedule", "book", "appointment", "follow-up", "followup"])
    appointment = None
    if wants_booking:
        # determine specialty
        specialty = None
        for s in ["cardiology", "general", "dermatology"]:
            if s in lower:
                specialty = s
        if not specialty:
            return refuse_action("Please specify specialty to find slots and book appointment")
        # find slots
        slots = find_slots({"specialty": specialty})
        steps.append({"step": "find_slots", "result_count": len(slots)})
        if not slots:
            return refuse_action("No available slots for the requested specialty")
        # pick first suitable slot (deterministic)
        chosen = slots[0]
        datetime_str = chosen.get("start")
        # book appointment using the simulator
        appt = book_appointment({"patient_id": patient_id, "specialty": specialty, "datetime": datetime_str, "dry_run": dry_run})
        steps.append({"step": "book_appointment", "result": appt})
        appointment = appt

    # Audit the orchestration result
    audit_log({"action": "orchestrate", "query": query, "steps": steps, "result": {"appointment": appointment, "insurance": insurance_result}})

    return {"status": "ok", "function": "orchestrator", "steps": steps, "result": {"appointment": appointment, "insurance": insurance_result}}

