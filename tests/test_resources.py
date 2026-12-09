
import pytest
from unittest.mock import patch

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import create_app
from app.database import Base, get_db
from app.api.auth import get_current_user


app = create_app(initialize_database=False)

# Separate in-memory SQLite database for tests
TEST_DATABASE_URL = "sqlite://"

test_engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

TestingSessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=test_engine,
)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


def override_get_current_user():
    return {
        "sub": "test-user-123",
        "token_use": "access",
    }


@pytest.fixture(autouse=True)
def setup_test_database():
    Base.metadata.create_all(bind=test_engine)

    app.dependency_overrides[get_db] = override_get_db
    app.dependency_overrides[get_current_user] = (
        override_get_current_user
    )

    yield

    app.dependency_overrides.clear()
    Base.metadata.drop_all(bind=test_engine)


client = TestClient(app)


def test_health_endpoint():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_resource_crud_flow():
    resource_id = "TEST-DAY5-001"

    payload = {
        "resource_id": resource_id,
        "resource_name": "AETHER-X-Test-Server",
        "resource_type": "EC2",
        "region": "ap-south-1",
        "status": "running",
        "cpu_usage": 35.5,
    }

    create_response = client.post(
        "/api/v1/resources/",
        json=payload,
    )
    assert create_response.status_code == 201

    duplicate_response = client.post(
        "/api/v1/resources/",
        json=payload,
    )
    assert duplicate_response.status_code == 409

    get_response = client.get(
        f"/api/v1/resources/{resource_id}"
    )
    assert get_response.status_code == 200
    assert get_response.json()["resource_id"] == resource_id

    update_payload = {
        "resource_name": "AETHER-X-Updated-Test-Server",
        "resource_type": "EC2",
        "region": "ap-south-1",
        "status": "warning",
        "cpu_usage": 88.5,
    }

    update_response = client.put(
        f"/api/v1/resources/{resource_id}",
        json=update_payload,
    )
    assert update_response.status_code == 200
    assert update_response.json()["resource"]["cpu_usage"] == 88.5

    filter_response = client.get(
        "/api/v1/resources/",
        params={"min_cpu": 80},
    )
    assert filter_response.status_code == 200

    matching_ids = [
        resource["resource_id"]
        for resource in filter_response.json()["resources"]
    ]
    assert resource_id in matching_ids

    delete_response = client.delete(
        f"/api/v1/resources/{resource_id}"
    )
    assert delete_response.status_code == 200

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
        "cpu_usage": 150,
    }

    response = client.post(
        "/api/v1/resources/",
        json=payload,
    )
    assert response.status_code == 422


def test_filter_resources_by_status():
    resource_id = "TEST-WARNING-001"

    payload = {
        "resource_id": resource_id,
        "resource_name": "Warning-Test-Server",
        "resource_type": "EC2",
        "region": "ap-south-1",
        "status": "warning",
        "cpu_usage": 85.0,
    }

    create_response = client.post(
        "/api/v1/resources/",
        json=payload,
    )
    assert create_response.status_code == 201

    response = client.get(
        "/api/v1/resources/",
        params={"status": "warning"},
    )
    assert response.status_code == 200

    resources = response.json()["resources"]

    matching_resources = [
        resource
        for resource in resources
        if resource["resource_id"] == resource_id
    ]
    assert len(matching_resources) == 1

    client.delete(f"/api/v1/resources/{resource_id}")


def test_invalid_resource_type():
    payload = {
        "resource_id": "TEST-INVALID-TYPE-001",
        "resource_name": "Invalid-Type-Server",
        "resource_type": "LAMBDA",
        "region": "ap-south-1",
        "status": "running",
        "cpu_usage": 50,
    }

    response = client.post(
        "/api/v1/resources/",
        json=payload,
    )

    assert response.status_code == 422


def test_missing_resource_returns_404():
    response = client.get(
        "/api/v1/resources/RESOURCE-DOES-NOT-EXIST"
    )

    assert response.status_code == 404


def test_unhandled_exception_returns_generic_500():
    test_app = create_app(initialize_database=False)

    @test_app.get("/test-error")
    def trigger_error():
        raise RuntimeError("Secret internal error details")

    with TestClient(
        test_app,
        raise_server_exceptions=False,
    ) as test_client:
        response = test_client.get("/test-error")

    assert response.status_code == 500

    assert response.json() == {
        "error": "Internal Server Error",
        "message": "An unexpected error occurred.",
    }


# AWS CLOUDWATCH CPU API TESTS

def test_get_ec2_cpu_metrics_success():
    expected_datapoints = [
        {
            "timestamp": "2026-12-08T10:00:00+00:00",
            "cpu_utilization": 35.5,
            "unit": "Percent",
        }
    ]

    with patch(
        "app.api.resources.get_ec2_cpu_utilization",
        return_value=expected_datapoints,
    ) as mock_cpu:
        response = client.get(
            "/api/v1/resources/aws/ec2/i-12345678/cpu",
            params={"hours": 1},
        )

    assert response.status_code == 200

    data = response.json()

    assert data["cloud_provider"] == "AWS"
    assert data["service"] == "EC2"
    assert data["instance_id"] == "i-12345678"
    assert data["region"] == "us-east-1"
    assert data["metric"] == "CPUUtilization"
    assert data["hours"] == 1
    assert data["total_datapoints"] == 1
    assert data["datapoints"] == expected_datapoints

    mock_cpu.assert_called_once_with(
        instance_id="i-12345678",
        region="us-east-1",
        hours=1,
    )


def test_get_ec2_cpu_metrics_empty_datapoints():
    with patch(
        "app.api.resources.get_ec2_cpu_utilization",
        return_value=[],
    ):
        response = client.get(
            "/api/v1/resources/aws/ec2/i-12345678/cpu"
        )

    assert response.status_code == 200
    assert response.json()["total_datapoints"] == 0
    assert response.json()["datapoints"] == []


def test_get_ec2_cpu_metrics_invalid_instance_id():
    response = client.get(
        "/api/v1/resources/aws/ec2/invalid-instance/cpu"
    )

    assert response.status_code == 422


@pytest.mark.parametrize("hours", [0, 25])
def test_get_ec2_cpu_metrics_invalid_hours(hours):
    response = client.get(
        "/api/v1/resources/aws/ec2/i-12345678/cpu",
        params={"hours": hours},
    )

    assert response.status_code == 422


def test_get_ec2_cpu_metrics_aws_failure():
    with patch(
        "app.api.resources.get_ec2_cpu_utilization",
        side_effect=Exception("AWS internal error"),
    ):
        response = client.get(
            "/api/v1/resources/aws/ec2/i-12345678/cpu"
        )

    assert response.status_code == 502

    assert response.json() == {
        "detail": (
            "Unable to retrieve EC2 CPU metrics from CloudWatch."
        )
    }


def test_get_ec2_cpu_metrics_requires_authentication():
    test_app = create_app(initialize_database=False)

    with TestClient(test_app) as test_client:
        response = test_client.get(
            "/api/v1/resources/aws/ec2/i-12345678/cpu"
        )

    assert response.status_code == 401
