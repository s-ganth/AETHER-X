"""Region-wise AWS cost from Cost Explorer, cached because every request is billed."""
import threading
import time
from datetime import date
from decimal import Decimal

import boto3

CACHE_TTL_SECONDS = 6 * 60 * 60

_cache: dict[tuple[date, date], tuple[float, dict]] = {}
_lock = threading.Lock()


def clear_region_cache() -> None:
    with _lock:
        _cache.clear()


def get_region_costs(start: date, end: date) -> dict:
    """Return cost per AWS region. `end` is exclusive."""
    key = (start, end)

    with _lock:
        cached = _cache.get(key)
        if cached and time.monotonic() - cached[0] < CACHE_TTL_SECONDS:
            return {**cached[1], "cached": True}

        result = _fetch_region_costs(start, end)
        _cache[key] = (time.monotonic(), result)

    return {**result, "cached": False}


def _fetch_region_costs(start: date, end: date) -> dict:
    client = boto3.client("ce", region_name="us-east-1")

    request = {
        "TimePeriod": {"Start": start.isoformat(), "End": end.isoformat()},
        "Granularity": "MONTHLY",
        "Metrics": ["UnblendedCost"],
        "GroupBy": [{"Type": "DIMENSION", "Key": "REGION"}],
    }

    regions: dict[str, Decimal] = {}
    estimated = False
    currency = "USD"

    while True:
        response = client.get_cost_and_usage(**request)

        for result in response.get("ResultsByTime", []):
            if result.get("Estimated"):
                estimated = True

            for group in result.get("Groups", []):
                region = group["Keys"][0]
                cost = group["Metrics"]["UnblendedCost"]
                currency = cost.get("Unit", currency)
                regions[region] = regions.get(region, Decimal("0")) + Decimal(cost["Amount"])

        token = response.get("NextPageToken")
        if not token:
            break
        request["NextPageToken"] = token

    return {
        "start_date": start.isoformat(),
        "end_date_exclusive": end.isoformat(),
        "currency": currency,
        "estimated": estimated,
        "total": float(sum(regions.values(), Decimal("0"))),
        "regions": [
            {
                "region": name,
                "label": "Global / no region" if name == "NoRegion" else name,
                "amount": float(amount),
            }
            for name, amount in sorted(regions.items(), key=lambda i: i[1], reverse=True)
        ],
    }
