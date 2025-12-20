from function_agent import run_agent

examples = [
    ("Schedule a cardiology follow-up for patient Ravi Kumar next week and check insurance eligibility", True),
    ("Book appointment for patient_id:p-001 cardiology 2025-12-23T10:00:00", True),
    ("Find slots for cardiology next week", False),
    ("Check insurance for patient_id:p-001", False),
    ("What should I do for chest pain?", False),
    ("Say Hi", False)
]

if __name__ == "__main__":
    for q, dry in examples:
        print("Query:", q)
        r = run_agent(q, dry_run=dry)
        print("Result:", r)
        print("---")
