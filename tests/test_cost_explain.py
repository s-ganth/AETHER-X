import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from unittest.mock import patch

import pytest
from fastapi.testclient import TestClient

from app.api import cost_explain
from app.api.auth import get_current_user
from app.main import create_app
from app.services.ai_explainer import AiNotConfigured, AiUnavailable

TODAY = datetime.now(timezone.utc).date()
RECENT = (TODAY - timedelta(days=3)).isoformat()
URL = f"/api/v1/costs/explain?date={RECENT}"
EVIDENCE = {"date": RECENT, "contributors": []}


@pytest.fixture
def mocks():
    with patch.object(cost_explain, "get_spike_evidence") as ev, patch.object(
        cost_explain, "explain_evidence"
    ) as ai:
        ev.return_value = EVIDENCE
        ai.return_value = {"summary": "text", "model": "m", "ai_generated": True, "cached": False}
        yield ev, ai


@pytest.fixture
def client():
    app = create_app(initialize_database=False)
    app.dependency_overrides[get_current_user] = lambda: {"sub": "test"}
    return TestClient(app)


def test_returns_summary_with_evidence(mocks, client):
    data = client.get(URL).json()

    assert data["summary"] == "text"
    assert data["recommendation_only"] is True
    assert data["evidence"] == EVIDENCE


def test_bad_dates_never_call_aws_or_ai(mocks, client):
    ev, ai = mocks
    assert client.get(f"/api/v1/costs/explain?date={TODAY.isoformat()}").status_code == 422
    assert client.get("/api/v1/costs/explain").status_code == 422
    ev.assert_not_called()
    ai.assert_not_called()


def test_missing_ai_key_gives_503(mocks, client):
    mocks[1].side_effect = AiNotConfigured()

    assert client.get(URL).status_code == 503


def test_ai_failure_gives_502(mocks, client):
    mocks[1].side_effect = AiUnavailable()

    assert client.get(URL).status_code == 502


def test_login_is_required(mocks):
    response = TestClient(create_app(initialize_database=False)).get(URL)

    assert response.status_code in (401, 403)
    mocks[1].assert_not_called()
