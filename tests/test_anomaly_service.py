import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))

from app.services.anomaly_service import find_anomalies


def days(*amounts):
    return [
        {"date": f"2026-12-{i:02d}", "amount": amount}
        for i, amount in enumerate(amounts, start=1)
    ]


def test_spike_is_flagged():
    result = find_anomalies(days(0.001, 0.001, 0.001, 0.001, 0.02))
    assert [item["date"] for item in result] == ["2026-12-05"]


def test_steady_cost_is_not_flagged():
    assert find_anomalies(days(*[0.5] * 8)) == []


def test_tiny_increase_is_ignored():
    assert find_anomalies(days(0, 0, 0, 0, 0.005)) == []


def test_needs_enough_history():
    assert find_anomalies(days(0, 0, 5)) == []
