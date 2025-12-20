from fastapi.testclient import TestClient
from api_simulator import app
client = TestClient(app)
res = client.post('/query', json={'query': 'Book appointment for patient_id:p-001 cardiology 2025-12-23T10:00:00', 'dry_run': True})
print('status_code', res.status_code)
print(res.json())
