import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from unittest.mock import patch

import pytest
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient

from app.api.auth import get_current_user
from app.main import create_app
from app.services import region_cost_service

URL = "/api/v1/costs/regions?start=2026-12-01&end=2026-12-10"


def response_with(*pairs):
    return {
        "ResultsByTime": [{
            "Estimated": True,
            "Groups": [
                {"Keys": [region], "Metrics": {"UnblendedCost": {"Amount": amount, "Unit": "USD"}}}
                for region, amount in pairs
            ],
        }]
    }


@pytest.fixture(autouse=True)
def empty_cache():
    region_cost_service.clear_region_cache()
    yield
    region_cost_service.clear_region_cache()


@pytest.fixture
def aws():
    with patch.object(region_cost_service.boto3, "client") as factory:
        yield factory.return_value


@pytest.fixture
def client():
    app = create_app(initialize_database=False)
    app.dependency_overrides[get_current_user] = lambda: {"sub": "test"}
    return TestClient(app)


def test_regions_sorted_and_labelled(aws, client):
    aws.get_cost_and_usage.return_value = response_with(
        ("us-east-1", "0.01"), ("NoRegion", "0.02")
    )
    data = client.get(URL).json()

    assert data["regions"][0]["label"] == "Global / no region"
    assert data["total"] == 0.03


def test_second_request_uses_cache(aws, client):
    aws.get_cost_and_usage.return_value = response_with(("us-east-1", "1"))

    client.get(URL)
    assert client.get(URL).json()["cached"] is True
    assert aws.get_cost_and_usage.call_count == 1


def test_invalid_range_never_calls_aws(aws, client):
    assert client.get("/api/v1/costs/regions?start=2026-12-10&end=2026-12-01").status_code == 422
    aws.get_cost_and_usage.assert_not_called()


def test_aws_error_is_hidden(aws, client):
    aws.get_cost_and_usage.side_effect = ClientError(
        {"Error": {"Code": "AccessDeniedException", "Message": "secret"}}, "GetCostAndUsage"
    )
    response = client.get(URL)

    assert response.status_code == 502
    assert "secret" not in response.text


def test_login_is_required(aws):
    response = TestClient(create_app(initialize_database=False)).get(URL)

    assert response.status_code in (401, 403)
    aws.get_cost_and_usage.assert_not_called()
