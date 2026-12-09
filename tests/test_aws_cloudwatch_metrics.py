
from datetime import datetime, timezone
from unittest.mock import patch

import pytest

from app.services.aws_service import get_ec2_cloudwatch_metrics


# DAY 21: CLOUDWATCH MULTI-METRIC SERVICE TESTS


@pytest.fixture()
def cloudwatch_response():
    timestamp = datetime(2026, 12, 9, 10, 0, tzinfo=timezone.utc)

    return {
        "MetricDataResults": [
            {
                "Id": "cpu_utilization",
                "Timestamps": [timestamp],
                "Values": [25.5],
            },
            {
                "Id": "network_in",
                "Timestamps": [timestamp],
                "Values": [1024.0],
            },
            {
                "Id": "network_out",
                "Timestamps": [timestamp],
                "Values": [2048.0],
            },
            {
                "Id": "status_check_failed",
                "Timestamps": [timestamp],
                "Values": [0.0],
            },
            {
                "Id": "status_check_failed_instance",
                "Timestamps": [timestamp],
                "Values": [0.0],
            },
            {
                "Id": "status_check_failed_system",
                "Timestamps": [timestamp],
                "Values": [0.0],
            },
        ]
    }


def test_cloudwatch_service_returns_all_six_metrics(
    cloudwatch_response,
):
    with patch("app.services.aws_service.boto3.client") as mock_client:
        mock_cloudwatch = mock_client.return_value
        mock_cloudwatch.get_metric_data.return_value = cloudwatch_response

        result = get_ec2_cloudwatch_metrics(
            instance_id="i-12345678",
            region="ap-south-1",
            hours=1,
            period=300,
        )

    assert result["instance_id"] == "i-12345678"
    assert result["region"] == "ap-south-1"
    assert result["period_seconds"] == 300
    assert result["time_range_hours"] == 1

    metrics = result["metrics"]

    assert len(metrics) == 6
    assert metrics["cpu_utilization"][0]["value"] == 25.5
    assert metrics["cpu_utilization"][0]["unit"] == "Percent"

    assert metrics["network_in"][0]["value"] == 1024.0
    assert metrics["network_in"][0]["unit"] == "Bytes"

    assert metrics["network_out"][0]["value"] == 2048.0
    assert metrics["network_out"][0]["unit"] == "Bytes"

    assert metrics["status_check_failed"][0]["value"] == 0.0
    assert metrics["status_check_failed"][0]["unit"] == "Count"

    assert metrics["status_check_failed_instance"][0]["value"] == 0.0
    assert metrics["status_check_failed_system"][0]["value"] == 0.0

    mock_client.assert_called_once_with(
        "cloudwatch",
        region_name="ap-south-1",
    )


def test_cloudwatch_service_builds_correct_metric_queries():
    with patch("app.services.aws_service.boto3.client") as mock_client:
        mock_cloudwatch = mock_client.return_value
        mock_cloudwatch.get_metric_data.return_value = {
            "MetricDataResults": []
        }

        get_ec2_cloudwatch_metrics(
            instance_id="i-12345678",
            region="us-east-1",
            hours=2,
            period=60,
        )

    request = mock_cloudwatch.get_metric_data.call_args.kwargs
    queries = request["MetricDataQueries"]

    assert len(queries) == 6

    expected_queries = {
        "cpu_utilization": ("CPUUtilization", "Average"),
        "network_in": ("NetworkIn", "Sum"),
        "network_out": ("NetworkOut", "Sum"),
        "status_check_failed": ("StatusCheckFailed", "Maximum"),
        "status_check_failed_instance": (
            "StatusCheckFailed_Instance",
            "Maximum",
        ),
        "status_check_failed_system": (
            "StatusCheckFailed_System",
            "Maximum",
        ),
    }

    actual_queries = {
        query["Id"]: query
        for query in queries
    }

    for metric_id, (metric_name, statistic) in expected_queries.items():
        query = actual_queries[metric_id]

        assert query["MetricStat"]["Metric"]["Namespace"] == "AWS/EC2"
        assert query["MetricStat"]["Metric"]["MetricName"] == metric_name
        assert query["MetricStat"]["Metric"]["Dimensions"] == [
            {
                "Name": "InstanceId",
                "Value": "i-12345678",
            }
        ]
        assert query["MetricStat"]["Stat"] == statistic
        assert query["MetricStat"]["Period"] == 60
        assert query["ReturnData"] is True

    assert request["ScanBy"] == "TimestampAscending"


def test_cloudwatch_service_handles_pagination():
    first_timestamp = datetime(
        2026, 12, 9, 10, 0, tzinfo=timezone.utc
    )
    second_timestamp = datetime(
        2026, 12, 9, 10, 5, tzinfo=timezone.utc
    )

    first_page = {
        "MetricDataResults": [
            {
                "Id": "cpu_utilization",
                "Timestamps": [first_timestamp],
                "Values": [20.0],
            }
        ],
        "NextToken": "next-page-token",
    }

    second_page = {
        "MetricDataResults": [
            {
                "Id": "cpu_utilization",
                "Timestamps": [second_timestamp],
                "Values": [30.0],
            }
        ]
    }

    with patch("app.services.aws_service.boto3.client") as mock_client:
        mock_cloudwatch = mock_client.return_value
        mock_cloudwatch.get_metric_data.side_effect = [
            first_page,
            second_page,
        ]

        result = get_ec2_cloudwatch_metrics(
            instance_id="i-12345678",
        )

    cpu_points = result["metrics"]["cpu_utilization"]

    assert len(cpu_points) == 2
    assert cpu_points[0]["value"] == 20.0
    assert cpu_points[1]["value"] == 30.0

    assert mock_cloudwatch.get_metric_data.call_count == 2

    second_request = (
        mock_cloudwatch.get_metric_data.call_args_list[1].kwargs
    )

    assert second_request["NextToken"] == "next-page-token"


def test_cloudwatch_service_sorts_datapoints_by_timestamp():
    earlier = datetime(
        2026, 12, 9, 10, 0, tzinfo=timezone.utc
    )
    later = datetime(
        2026, 12, 9, 10, 5, tzinfo=timezone.utc
    )

    response = {
        "MetricDataResults": [
            {
                "Id": "cpu_utilization",
                "Timestamps": [later, earlier],
                "Values": [40.0, 20.0],
            }
        ]
    }

    with patch("app.services.aws_service.boto3.client") as mock_client:
        mock_client.return_value.get_metric_data.return_value = response

        result = get_ec2_cloudwatch_metrics("i-12345678")

    points = result["metrics"]["cpu_utilization"]

    assert points[0]["value"] == 20.0
    assert points[1]["value"] == 40.0
    assert points[0]["timestamp"] < points[1]["timestamp"]


@pytest.mark.parametrize("hours", [0, -1, 25, 100])
def test_cloudwatch_service_rejects_invalid_hours(hours):
    with pytest.raises(ValueError, match="hours must be between 1 and 24"):
        get_ec2_cloudwatch_metrics(
            instance_id="i-12345678",
            hours=hours,
        )


@pytest.mark.parametrize("period", [0, 30, 120, 600])
def test_cloudwatch_service_rejects_invalid_period(period):
    with pytest.raises(
        ValueError,
        match="period must be either 60 or 300 seconds",
    ):
        get_ec2_cloudwatch_metrics(
            instance_id="i-12345678",
            period=period,
        )
