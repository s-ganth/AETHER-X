import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from unittest.mock import MagicMock, patch

import httpx
import pytest

from app.services import ai_explainer

EVIDENCE = {"date": "2026-12-09", "contributors": [{"service": "AWS Cost Explorer"}], "cached": False}


def ok_response(text="Cost Explorer caused the spike."):
    response = MagicMock()
    response.status_code = 200
    response.json.return_value = {"content": [{"type": "text", "text": text}]}
    return response


@pytest.fixture(autouse=True)
def clean(monkeypatch):
    ai_explainer.clear_explanation_cache()
    monkeypatch.setenv("ANTHROPIC_API_KEY", "test-key-123")
    yield
    ai_explainer.clear_explanation_cache()


def test_summary_is_returned_and_key_sent_only_in_header():
    with patch.object(ai_explainer.httpx, "post", return_value=ok_response()) as post:
        result = ai_explainer.explain_evidence(EVIDENCE)

    assert result["summary"] == "Cost Explorer caused the spike."
    assert result["ai_generated"] is True
    kwargs = post.call_args.kwargs
    assert kwargs["headers"]["x-api-key"] == "test-key-123"
    assert "test-key-123" not in str(kwargs["json"])
    assert "AWS Cost Explorer" in kwargs["json"]["messages"][0]["content"]


def test_missing_key_raises_without_calling_api(monkeypatch):
    monkeypatch.delenv("ANTHROPIC_API_KEY", raising=False)
    with patch.object(ai_explainer.httpx, "post") as post:
        with pytest.raises(ai_explainer.AiNotConfigured):
            ai_explainer.explain_evidence(EVIDENCE)
    post.assert_not_called()


def test_same_evidence_is_cached():
    with patch.object(ai_explainer.httpx, "post", return_value=ok_response()) as post:
        ai_explainer.explain_evidence(EVIDENCE)
        second = ai_explainer.explain_evidence(EVIDENCE)

    assert second["cached"] is True
    assert post.call_count == 1


def test_network_error_becomes_unavailable():
    with patch.object(ai_explainer.httpx, "post", side_effect=httpx.ConnectError("boom")):
        with pytest.raises(ai_explainer.AiUnavailable):
            ai_explainer.explain_evidence(EVIDENCE)


def test_bad_status_becomes_unavailable():
    bad = MagicMock()
    bad.status_code = 401
    with patch.object(ai_explainer.httpx, "post", return_value=bad):
        with pytest.raises(ai_explainer.AiUnavailable):
            ai_explainer.explain_evidence(EVIDENCE)
