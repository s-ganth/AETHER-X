import logging
from datetime import date, datetime, timedelta, timezone

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, HTTPException

from app.api.auth import get_current_user
from app.services.ai_explainer import AiNotConfigured, AiUnavailable, explain_evidence
from app.services.investigation_service import get_spike_evidence

logger = logging.getLogger(__name__)

MAX_AGE_DAYS = 90

router = APIRouter(
    prefix="/api/v1/costs",
    tags=["Cost Intelligence"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/explain")
def explain_spike(date: date):
    """AI explanation of a cost spike. Recommendations only, nothing is changed."""
    today = datetime.now(timezone.utc).date()

    if date >= today:
        raise HTTPException(422, "date must be before today (today's cost is incomplete)")
    if (today - date).days > MAX_AGE_DAYS:
        raise HTTPException(422, f"date cannot be older than {MAX_AGE_DAYS} days")

    try:
        evidence = get_spike_evidence(date)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "Unknown")
        logger.error("Cost evidence failed: %s", code)
        raise HTTPException(502, "Cost Explorer request failed")
    except BotoCoreError as exc:
        logger.error("Cost evidence connection failed: %s", type(exc).__name__)
        raise HTTPException(502, "Unable to connect to AWS Cost Explorer")

    try:
        explanation = explain_evidence(evidence)
    except AiNotConfigured:
        raise HTTPException(503, "AI explanation is not configured")
    except AiUnavailable:
        raise HTTPException(502, "AI explanation is unavailable")

    return {
        "date": evidence["date"],
        **explanation,
        "recommendation_only": True,
        "evidence": evidence,
    }
