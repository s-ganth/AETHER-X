import logging
from datetime import date, datetime, timedelta, timezone

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, Depends, HTTPException

from app.api.auth import get_current_user
from app.services.anomaly_service import find_anomalies
from app.services.cost_service import get_cost_summary

logger = logging.getLogger(__name__)

MAX_RANGE_DAYS = 90

router = APIRouter(
    prefix="/api/v1/costs",
    tags=["Cost Intelligence"],
    dependencies=[Depends(get_current_user)],
)


@router.get("/summary")
def cost_summary(start: date | None = None, end: date | None = None):
    today = datetime.now(timezone.utc).date()
    end = end or today

    # Default: month of the day before `end`, so the 1st of a month still works.
    start = start or (end - timedelta(days=1)).replace(day=1)

    if end > today:
        raise HTTPException(422, "end cannot be in the future")
    if start >= end:
        raise HTTPException(422, "start must be before end")
    if (end - start).days > MAX_RANGE_DAYS:
        raise HTTPException(422, f"range cannot exceed {MAX_RANGE_DAYS} days")

    try:
        summary = get_cost_summary(start, end)
        return {**summary, "anomalies": find_anomalies(summary["daily"])}
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "Unknown")
        logger.error("Cost Explorer request failed: %s", code)
        if code == "AccessDeniedException":
            raise HTTPException(502, "Cost Explorer access denied for the backend")
        raise HTTPException(502, "Cost Explorer request failed")
    except BotoCoreError as exc:
        logger.error("Cost Explorer connection failed: %s", type(exc).__name__)
        raise HTTPException(502, "Unable to connect to AWS Cost Explorer")
