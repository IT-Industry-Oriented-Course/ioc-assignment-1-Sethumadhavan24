def get_patient_record(patient_id: str) -> str:
    return f"Patient {patient_id}: Age 55, BP 140/90, Diabetic"

def schedule_followup(patient_id: str) -> str:
    return f"Follow-up scheduled for patient {patient_id}"

def generate_discharge_summary(patient_id: str) -> str:
    return f"Discharge summary generated for patient {patient_id}"
