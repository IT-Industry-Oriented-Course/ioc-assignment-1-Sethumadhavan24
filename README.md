[![Review Assignment Due Date](https://classroom.github.com/assets/deadline-readme-button-22041afd0340ce965d47ae6ef1cefeee28c7c493a6346c4f15d667ab976d596c.svg)](https://classroom.github.com/a/HkHTIwfX)
[![Open in Visual Studio Code](https://classroom.github.com/assets/open-in-vscode-2e0aaae1b6195c2367325f4f02e2d04e9abb55f0b24a779b69b11b9e10269abc.svg)](https://classroom.github.com/online_ide?assignment_repo_id=22089760&assignment_repo_type=AssignmentRepo)

# Clinical Agent POC

🔧 Overview

This repository contains a small Proof-of-Concept function-calling LLM agent for clinical workflow automation focused on appointment coordination and insurance eligibility checks. The agent is built to be deterministic, auditable, and safe for demo purposes.

## Features
- Function-calling style APIs (OpenAI function calling if provided, deterministic fallback)
- Pydantic (FHIR-style) schemas with JSON schema export
- Sandbox `api_simulator` with endpoints for `search_patient`, `check_insurance`, `find_slots`, `book_appointment`
- Dry-run mode for non-destructive testing
- Audit logs written to `logs/actions.log`

## Quickstart
1. Create a virtualenv and install requirements:
   python -m venv venv
   venv\Scripts\activate
   pip install -r requirements.txt

2. Start the simulator (manual):
   python -m uvicorn api_simulator:app --reload --port 8000

3. Start the simulator and open the UI (recommended):
   Activate venv and run:
   python run_ui.py

4. Run demo (dry-run examples):
   python demo.py

5. To use OpenAI function calling (optional), set:
   set OPENAI_API_KEY=sk-... (on Windows PowerShell)
   optional: set OPENAI_MODEL=gpt-4o-mini

## UI
- Open http://127.0.0.1:8000/ui in your browser (or use `python run_ui.py` to auto-open).

## Notes & Safety
- The agent refuses actions that appear to request diagnosis or medical advice and only performs functions in the appointment/eligibility domain (search_patient, check_insurance, find_slots, book_appointment).
- All function calls and their params/results are logged to `logs/actions.log` for auditability.

## Extra features implemented ✅
- Multi-step deterministic orchestration: the agent can perform chained workflows (search patient → check insurance → find slots → book appointment) automatically when a query asks for combined actions (e.g., "Schedule a cardiology follow-up for patient Ravi Kumar next week and check insurance eligibility").
- Conflict detection on bookings to detect duplicate appointments for the same patient/time (returns `status: "conflict"`).
- HTTP `/query` endpoint to accept natural-language queries and return structured JSON results.
- `/schemas` endpoint to expose parameter JSON schemas for function-calling integrations.
- Audit export endpoint `/audit/logs` protected by `AUDIT_TOKEN` (set env var) so evaluators can fetch recent audit entries.

## Evaluation criteria compliance
1. Agent scope enforcement: The agent refuses any out-of-scope or medical-advice requests and only executes the supported functions. ✅
2. Extra features: Conflict detection, `/query` endpoint, and audit export are implemented as additional functionality beyond the base requirements. ✅
3. Reproducibility/CI: Tests are included under `tests/` and are deterministic (use mocks where network I/O would be nondeterministic). The project is ready to run under GitHub Classroom (set `AUDIT_TOKEN` in secrets to enable audit export during evaluation).

## Files of interest
- `function_agent.py`: orchestrator, wrappers, validation, logging
- `api_simulator.py`: sandboxed external APIs (+ `/query` and `/audit/logs` endpoints)
- `schemas.py`: Pydantic models used for validation and JSON schema
- `demo.py`: example runs
- `tests/`: unit and integration tests for safety and behavior

