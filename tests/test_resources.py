
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_resource_crud_flow():
    resource_id = "TEST-DAY5-001"

    # Remove old test data if it exists
    client.delete(f"/api/v1/resources/{resource_id}")

    # 1. CREATE
    payload = {
        "resource_id": resource_id,
        "resource_name": "AETHER-X-Test-Server",
        "resource_type": "EC2",
        "region": "ap-south-1",
        "status": "running",
        "cpu_usage": 35.5
    }

    create_response = client.post(
        "/api/v1/resources/",
        json=payload
    )

    assert create_response.status_code == 201

    # 2. DUPLICATE CHECK
    duplicate_response = client.post(
        "/api/v1/resources/",
        json=payload
    )

    assert duplicate_response.status_code == 409

    # 3. READ
    get_response = client.get(
        f"/api/v1/resources/{resource_id}"
    )

    assert get_response.status_code == 200
    assert get_response.json()["resource_id"] == resource_id

    # 4. UPDATE
    update_payload = {
        "resource_name": "AETHER-X-Updated-Test-Server",
        "resource_type": "EC2",
        "region": "ap-south-1",
        "status": "warning",
        "cpu_usage": 88.5
    }

    update_response = client.put(
        f"/api/v1/resources/{resource_id}",
        json=update_payload
    )

    assert update_response.status_code == 200
    assert update_response.json()["resource"]["cpu_usage"] == 88.5

    # 5. FILTER
    filter_response = client.get(
        "/api/v1/resources/",
        params={"min_cpu": 80}
    )

    assert filter_response.status_code == 200

    matching_ids = [
        r["resource_id"]
        for r in filter_response.json()["resources"]
    ]

    assert resource_id in matching_ids

    # 6. DELETE
    delete_response = client.delete(
        f"/api/v1/resources/{resource_id}"
    )

    assert delete_response.status_code == 200

    # 7. VERIFY DELETION
    missing_response = client.get(
        f"/api/v1/resources/{resource_id}"
    )

    assert missing_response.status_code == 404


def test_invalid_cpu_value():
    payload = {
        "resource_id": "TEST-INVALID-001",
        "resource_name": "Invalid-CPU-Server",
        "resource_type": "EC2",
        "region": "ap-south-1",
        "status": "running",
        "cpu_usage": 150
    }

    response = client.post(
        "/api/v1/resources/",
        json=payload
    )

    assert response.status_code == 422
