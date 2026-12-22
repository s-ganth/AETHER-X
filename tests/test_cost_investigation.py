import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from unittest.mock import patch

import pytest
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient

from app.api import cost_investigation
from app.api.auth import get_current_user
from app.main import create_app

TODAY = datetime.now(timezone.utc).date()
RECENT = (TODAY - timedelta(days=3)).isoformat()
URL = f"/api/v1/costs/investigate?date={RECENT}"


@pytest.fixture
def evidence():
    with patch.object(cost_investigation, "get_spike_evidence") as mocked:
        yield mocked


@pytest.fixture
def client():
    app = create_app(initialize_database=False)
    app.dependency_overrides[get_current_user] = lambda: {"sub": "test"}
    return TestClient(app)


def test_returns_evidence(evidence, client):
    evidence.return_value = {"date": RECENT, "contributors": []}
    response = client.get(URL)

    assert response.status_code == 200
    assert response.json()["date"] == RECENT


def test_date_is_required(evidence, client):
    assert client.get("/api/v1/costs/investigate").status_code == 422
    evidence.assert_not_called()


def test_today_and_future_are_rejected(evidence, client):
    assert client.get(f"/api/v1/costs/investigate?date={TODAY.isoformat()}").status_code == 422
    future = (TODAY + timedelta(days=2)).isoformat()
    assert client.get(f"/api/v1/costs/investigate?date={future}").status_code == 422
    evidence.assert_not_called()


def test_too_old_date_is_rejected(evidence, client):
    old = (TODAY - timedelta(days=200)).isoformat()

    assert client.get(f"/api/v1/costs/investigate?date={old}").status_code == 422
    evidence.assert_not_called()


def test_aws_error_is_hidden(evidence, client):
    evidence.side_effect = ClientError(
        {"Error": {"Code": "AccessDeniedException", "Message": "secret"}}, "GetCostAndUsage"
    )
    response = client.get(URL)

    assert response.status_code == 502
    assert "secret" not in response.text


def test_login_is_required(evidence):
    response = TestClient(create_app(initialize_database=False)).get(URL)

    assert response.status_code in (401, 403)
    evidence.assert_not_called()
