import sys
from datetime import date
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from unittest.mock import patch

import pytest

from app.services import investigation_service as svc

SPIKE = date(2026, 12, 9)


def day(start, *groups):
    return {
        "TimePeriod": {"Start": start},
        "Estimated": True,
        "Groups": [
            {
                "Keys": [service, region],
                "Metrics": {"UnblendedCost": {"Amount": amount, "Unit": "USD"}},
            }
            for service, region, amount in groups
        ],
    }


@pytest.fixture(autouse=True)
def empty_cache():
    svc.clear_evidence_cache()
    yield
    svc.clear_evidence_cache()


@pytest.fixture
def aws():
    with patch.object(svc.boto3, "client") as factory:
        yield factory.return_value


def test_top_contributor_is_found(aws):
    aws.get_cost_and_usage.return_value = {
        "ResultsByTime": [
            day("2026-12-08", ("Amazon EC2", "us-east-1", "0.01")),
            day(
                "2026-12-09",
                ("Amazon EC2", "us-east-1", "0.01"),
                ("AWS Cost Explorer", "us-east-1", "0.05"),
            ),
        ]
    }
    data = svc.get_spike_evidence(SPIKE)

    assert data["spike_total"] == 0.06
    assert data["baseline_average_total"] == 0.01
    assert data["contributors"][0]["service"] == "AWS Cost Explorer"
    assert data["contributors"][0]["share_of_increase_pct"] == 100.0
    assert len(data["contributors"]) == 1


def test_one_billed_request_with_correct_period(aws):
    aws.get_cost_and_usage.return_value = {"ResultsByTime": []}
    svc.get_spike_evidence(SPIKE)

    period = aws.get_cost_and_usage.call_args.kwargs["TimePeriod"]
    assert period == {"Start": "2026-12-02", "End": "2026-12-10"}
    assert aws.get_cost_and_usage.call_count == 1


def test_second_call_uses_cache(aws):
    aws.get_cost_and_usage.return_value = {"ResultsByTime": []}

    assert svc.get_spike_evidence(SPIKE)["cached"] is False
    assert svc.get_spike_evidence(SPIKE)["cached"] is True
    assert aws.get_cost_and_usage.call_count == 1


def test_no_baseline_history(aws):
    aws.get_cost_and_usage.return_value = {
        "ResultsByTime": [day("2026-12-09", ("Amazon S3", "us-west-2", "0.02"))]
    }
    data = svc.get_spike_evidence(SPIKE)

    assert data["baseline_days_used"] == 0
    assert data["contributors"][0]["increase"] == 0.02
