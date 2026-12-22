import logging
from datetime import date, datetime, timedelta, timezone

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, HTTPException

from app.api.auth import get_current_user
from app.services.investigation_service import get_spike_evidence

logger = logging.getLogger(__name__)

MAX_AGE_DAYS = 90

router = APIRouter(
    prefix="/api/v1/costs",
    tags=["Cost Intelligence"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/investigate")
def investigate_spike(date: date):
    """Read-only evidence for the cost on one past day."""
    today = datetime.now(timezone.utc).date()

    if date >= today:
        raise HTTPException(422, "date must be before today (today's cost is incomplete)")
    if (today - date).days > MAX_AGE_DAYS:
        raise HTTPException(422, f"date cannot be older than {MAX_AGE_DAYS} days")

    try:
        return get_spike_evidence(date)
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "Unknown")
        logger.error("Cost investigation failed: %s", code)
        raise HTTPException(502, "Cost Explorer request failed")
    except BotoCoreError as exc:
        logger.error("Cost investigation connection failed: %s", type(exc).__name__)
        raise HTTPException(502, "Unable to connect to AWS Cost Explorer")
