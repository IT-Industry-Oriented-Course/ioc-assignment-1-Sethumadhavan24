from pydantic import BaseModel, Field
from typing import List, Optional, Dict, Any

class Patient(BaseModel):
    patient_id: str = Field(...)
    name: str = Field(...)
    dob: str = Field(...)

    model_config = {
        "json_schema_extra": {
            "patient_id": {"example": "patient-123"},
            "name": {"example": "Ravi Kumar"},
            "dob": {"example": "1975-01-15"},
        }
    }

class InsuranceStatus(BaseModel):
    patient_id: str
    eligible: bool
    provider: Optional[str] = None
    details: Optional[Dict[str, Any]] = None

class Slot(BaseModel):
    start: str
    end: str
    resource_id: Optional[str] = None

class Appointment(BaseModel):
    appointment_id: str
    patient_id: str
    specialty: str
    datetime: str
    status: str

class SearchRequest(BaseModel):
    name: Optional[str] = None
    patient_id: Optional[str] = None

class CheckInsuranceRequest(BaseModel):
    patient_id: str
    provider: Optional[str] = None

class FindSlotsRequest(BaseModel):
    specialty: str
    start_date: Optional[str] = None
    end_date: Optional[str] = None

class BookRequest(BaseModel):
    patient_id: str
    specialty: str
    datetime: str
    dry_run: Optional[bool] = False

# Helper to export JSON schemas for OpenAI / function-calling
def json_schema_for_model(model_cls):
    """Return JSON schema for a pydantic model (compat wrapper)."""
    return model_cls.model_json_schema()

