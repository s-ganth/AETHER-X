"""AWS Cost Explorer access with in-memory caching.

Every Cost Explorer API request (including each extra page) is billed,
so successful results are cached per date range.
"""
import threading
import time
from datetime import date
from decimal import Decimal

import boto3

CACHE_TTL_SECONDS = 6 * 60 * 60

_cache: dict[tuple[date, date], tuple[float, dict]] = {}
_lock = threading.Lock()


def clear_cost_cache() -> None:
    with _lock:
        _cache.clear()


def get_cost_summary(start: date, end: date) -> dict:
    """Return daily, monthly and service-wise cost. `end` is exclusive."""
    key = (start, end)

    # The lock stays held during the AWS call, so that simultaneous
    # dashboard requests do not each trigger a billed request.
    with _lock:
        cached = _cache.get(key)
        if cached and time.monotonic() - cached[0] < CACHE_TTL_SECONDS:
            return {**cached[1], "cached": True}

        summary = _fetch_cost_summary(start, end)
        _cache[key] = (time.monotonic(), summary)

    return {**summary, "cached": False}


def _fetch_cost_summary(start: date, end: date) -> dict:
    client = boto3.client("ce", region_name="us-east-1")

    request = {
        "TimePeriod": {"Start": start.isoformat(), "End": end.isoformat()},
        "Granularity": "DAILY",
        "Metrics": ["UnblendedCost"],
        "GroupBy": [{"Type": "DIMENSION", "Key": "SERVICE"}],
    }

    daily: dict[str, Decimal] = {}
    services: dict[str, Decimal] = {}
    estimated_days: set[str] = set()
    currency = "USD"

    while True:
        response = client.get_cost_and_usage(**request)

        for result in response.get("ResultsByTime", []):
            day = result["TimePeriod"]["Start"]
            daily.setdefault(day, Decimal("0"))

            if result.get("Estimated"):
                estimated_days.add(day)

            for group in result.get("Groups", []):
                service = group["Keys"][0]
                cost = group["Metrics"]["UnblendedCost"]
                amount = Decimal(cost["Amount"])
                currency = cost.get("Unit", currency)

                daily[day] += amount
                services[service] = services.get(service, Decimal("0")) + amount

        token = response.get("NextPageToken")
        if not token:
            break
        request["NextPageToken"] = token

    monthly: dict[str, Decimal] = {}
    for day, amount in daily.items():
        monthly[day[:7]] = monthly.get(day[:7], Decimal("0")) + amount

    return {
        "start_date": start.isoformat(),
        "end_date_exclusive": end.isoformat(),
        "currency": currency,
        "total": float(sum(daily.values(), Decimal("0"))),
        "estimated": bool(estimated_days),
        "daily": [
            {"date": d, "amount": float(a), "estimated": d in estimated_days}
            for d, a in sorted(daily.items())
        ],
        "monthly": [
            {"month": m, "amount": float(a)} for m, a in sorted(monthly.items())
        ],
        "services": [
            {"service": s, "amount": float(a)}
            for s, a in sorted(services.items(), key=lambda i: i[1], reverse=True)
        ],
    }
