import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from unittest.mock import MagicMock, patch

import pytest

from app.services import ai_explainer

BACKEND = Path(__file__).resolve().parents[1] / "backend" / "app"


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    ai_explainer.clear_explanation_cache()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-123")
    yield
    ai_explainer.clear_explanation_cache()


def test_ai_request_has_no_tools_and_forbids_actions():
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {"content": [{"type": "text", "text": "ok"}]}

    with patch.object(ai_explainer.httpx, "post", return_value=response) as post:
        ai_explainer.explain_evidence({"date": "2026-12-09", "contributors": []})

    body = post.call_args.kwargs["json"]
    assert "tools" not in body
    assert "tool_choice" not in body
    assert "cannot take actions" in body["system"].lower()


def test_ai_module_cannot_touch_aws():
    source = (BACKEND / "services" / "ai_explainer.py").read_text(encoding="utf-8")

    assert "boto3" not in source
    assert "botocore" not in source


def test_explain_endpoint_is_marked_recommendation_only():
    source = (BACKEND / "api" / "cost_explain.py").read_text(encoding="utf-8")

    assert '"recommendation_only": True' in source
