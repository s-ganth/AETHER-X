"""Collect read-only cost evidence for one spike day.

One Cost Explorer request (billed) covers the spike day and up to 7 days
before it, grouped by service and region. Results are cached.
"""
import threading
import time
from datetime import date, timedelta
from decimal import Decimal

import boto3

CACHE_TTL_SECONDS = 6 * 60 * 60
BASELINE_DAYS = 7
TOP_CONTRIBUTORS = 5

_cache: dict[date, tuple[float, dict]] = {}
_lock = threading.Lock()


def clear_evidence_cache() -> None:
    with _lock:
        _cache.clear()


def get_spike_evidence(spike_date: date) -> dict:
    """Return which service and region explain the cost on `spike_date`."""
    with _lock:
        cached = _cache.get(spike_date)
        if cached and time.monotonic() - cached[0] < CACHE_TTL_SECONDS:
            return {**cached[1], "cached": True}

        evidence = _fetch_evidence(spike_date)
        _cache[spike_date] = (time.monotonic(), evidence)

    return {**evidence, "cached": False}


def _fetch_evidence(spike_date: date) -> dict:
    start = spike_date - timedelta(days=BASELINE_DAYS)
    end = spike_date + timedelta(days=1)
    spike_key = spike_date.isoformat()

    client = boto3.client("ce", region_name="us-east-1")
    request = {
        "TimePeriod": {"Start": start.isoformat(), "End": end.isoformat()},
        "Granularity": "DAILY",
        "Metrics": ["UnblendedCost"],
        "GroupBy": [
            {"Type": "DIMENSION", "Key": "SERVICE"},
            {"Type": "DIMENSION", "Key": "REGION"},
        ],
    }

    spike_costs: dict[tuple[str, str], Decimal] = {}
    baseline_sums: dict[tuple[str, str], Decimal] = {}
    baseline_days: set[str] = set()
    estimated = False
    currency = "USD"

    while True:
        response = client.get_cost_and_usage(**request)

        for result in response.get("ResultsByTime", []):
            day = result["TimePeriod"]["Start"]
            if result.get("Estimated"):
                estimated = True
            if day != spike_key:
                baseline_days.add(day)

            for group in result.get("Groups", []):
                key = (group["Keys"][0], group["Keys"][1])
                cost = group["Metrics"]["UnblendedCost"]
                currency = cost.get("Unit", currency)
                amount = Decimal(cost["Amount"])
                target = spike_costs if day == spike_key else baseline_sums
                target[key] = target.get(key, Decimal("0")) + amount

        token = response.get("NextPageToken")
        if not token:
            break
        request["NextPageToken"] = token

    days = len(baseline_days)
    spike_total = sum(spike_costs.values(), Decimal("0"))
    baseline_total = (
        sum(baseline_sums.values(), Decimal("0")) / days if days else Decimal("0")
    )
    total_increase = spike_total - baseline_total

    rows = []
    for key in set(spike_costs) | set(baseline_sums):
        spike_amount = spike_costs.get(key, Decimal("0"))
        baseline = baseline_sums.get(key, Decimal("0")) / days if days else Decimal("0")
        increase = spike_amount - baseline
        if increase > 0:
            rows.append((key, spike_amount, baseline, increase))
    rows.sort(key=lambda row: row[3], reverse=True)

    contributors = [
        {
            "service": key[0],
            "region": key[1],
            "spike_amount": round(float(spike_amount), 6),
            "baseline_average": round(float(baseline), 6),
            "increase": round(float(increase), 6),
            "share_of_increase_pct": (
                round(float(increase / total_increase * 100), 1)
                if total_increase > 0
                else None
            ),
        }
        for key, spike_amount, baseline, increase in rows[:TOP_CONTRIBUTORS]
    ]

    return {
        "date": spike_key,
        "currency": currency,
        "estimated": estimated,
        "spike_total": round(float(spike_total), 6),
        "baseline_days_used": days,
        "baseline_average_total": round(float(baseline_total), 6),
        "contributors": contributors,
    }
