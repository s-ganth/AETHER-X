from datetime import date
from unittest.mock import patch

import pytest
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient

from app.api.auth import get_current_user
from app.main import create_app
from app.services import cost_service


def page(day, amount, token=None):
    result = {
        "ResultsByTime": [{
            "TimePeriod": {"Start": day},
            "Estimated": True,
            "Groups": [{
                "Keys": ["Amazon EC2"],
                "Metrics": {"UnblendedCost": {"Amount": amount, "Unit": "USD"}},
            }],
        }]
    }
    if token:
        result["NextPageToken"] = token
    return result


@pytest.fixture(autouse=True)
def empty_cache():
    cost_service.clear_cost_cache()
    yield
    cost_service.clear_cost_cache()


@pytest.fixture
def aws():
    with patch.object(cost_service.boto3, "client") as factory:
        yield factory.return_value


@pytest.fixture
def client():
    app = create_app(initialize_database=False)
    app.dependency_overrides[get_current_user] = lambda: {"sub": "test"}
    return TestClient(app)


URL = "/api/v1/costs/summary?start=2026-12-01&end=2026-12-03"


def test_totals_and_pagination(aws):
    aws.get_cost_and_usage.side_effect = [
        page("2026-12-01", "0.1", token="next"),
        page("2026-12-02", "0.2"),
    ]
    data = cost_service.get_cost_summary(date(2026, 12, 1), date(2026, 12, 3))

    assert data["total"] == 0.3
    assert data["services"] == [{"service": "Amazon EC2", "amount": 0.3}]
    assert data["estimated"] is True
    assert aws.get_cost_and_usage.call_count == 2


def test_second_request_uses_cache(aws, client):
    aws.get_cost_and_usage.return_value = page("2026-12-01", "1")

    assert client.get(URL).json()["cached"] is False
    assert client.get(URL).json()["cached"] is True
    assert aws.get_cost_and_usage.call_count == 1


def test_invalid_range_never_calls_aws(aws, client):
    response = client.get("/api/v1/costs/summary?start=2026-12-03&end=2026-12-01")

    assert response.status_code == 422
    aws.get_cost_and_usage.assert_not_called()


def test_aws_error_is_hidden(aws, client):
    aws.get_cost_and_usage.side_effect = ClientError(
        {"Error": {"Code": "AccessDeniedException", "Message": "secret arn"}},
        "GetCostAndUsage",
    )
    response = client.get(URL)

    assert response.status_code == 502
    assert "secret" not in response.text


def test_login_is_required(aws):
    response = TestClient(create_app(initialize_database=False)).get(URL)

    assert response.status_code in (401, 403)
    aws.get_cost_and_usage.assert_not_called()
