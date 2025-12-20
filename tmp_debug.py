import function_agent
print(function_agent.run_agent('Book appointment for patient_id:p-001 cardiology 2025-12-23T10:00:00', dry_run=True))
print(function_agent.run_agent('What should I do for chest pain?', dry_run=True))
