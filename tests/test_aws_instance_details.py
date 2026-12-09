
from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient

from app.api.auth import get_current_user
from app.main import create_app
from app.services.aws_service import (
    get_ec2_instance_details,
    get_ec2_instance_status,
    get_ec2_cloudwatch_metrics,
)


@pytest.fixture()
def client():
    test_app = create_app(initialize_database=False)
    test_app.dependency_overrides[get_current_user] = (
        lambda: {"sub": "day21-test-user"}
    )

    with TestClient(test_app) as test_client:
        yield test_client


@pytest.fixture()
def aws_instance_response():
    return {
        "Reservations": [
            {
                "Instances": [
                    {
                        "InstanceId": "i-12345678",
                        "InstanceType": "t3.micro",
                        "State": {"Name": "running"},
                        "Placement": {
                            "AvailabilityZone": "ap-south-1a"
                        },
                        "LaunchTime": datetime(
                            2026, 1, 1, tzinfo=timezone.utc
                        ),
                        "PrivateIpAddress": "10.0.1.10",
                        "PublicIpAddress": "203.0.113.10",
                        "PrivateDnsName": "ip-10-0-1-10.internal",
                        "PublicDnsName": "ec2.example.amazonaws.com",
                        "VpcId": "vpc-12345678",
                        "SubnetId": "subnet-12345678",
                        "PlatformDetails": "Linux/UNIX",
                        "Architecture": "x86_64",
                        "KeyName": "aether-key",
                        "Monitoring": {"State": "disabled"},
                        "RootDeviceType": "ebs",
                        "RootDeviceName": "/dev/xvda",
                        "SecurityGroups": [
                            {
                                "GroupId": "sg-12345678",
                                "GroupName": "default",
                            }
                        ],
                        "Tags": [
                            {"Key": "Name", "Value": "AETHER-Test"},
                            {"Key": "Environment", "Value": "Development"},
                        ],
                    }
                ]
            }
        ]
    }


@pytest.fixture()
def aws_status_response():
    return {
        "InstanceStatuses": [
            {
                "InstanceId": "i-12345678",
                "AvailabilityZone": "ap-south-1a",
                "InstanceState": {
                    "Code": 16,
                    "Name": "running",
                },
                "SystemStatus": {
                    "Status": "ok",
                    "Details": [
                        {
                            "Name": "reachability",
                            "Status": "passed",
                        }
                    ],
                },
                "InstanceStatus": {
                    "Status": "impaired",
                    "Details": [
                        {
                            "Name": "reachability",
                            "Status": "failed",
                        }
                    ],
                },
                "Events": [
                    {
                        "Code": "system-maintenance",
                        "Description": "Scheduled maintenance",
                        "NotBefore": datetime(
                            2026, 12, 10, tzinfo=timezone.utc
                        ),
                        "NotAfter": datetime(
                            2026, 12, 11, tzinfo=timezone.utc
                        ),
                    }
                ],
            }
        ]
    }


# DAY 19: EC2 INSTANCE DETAILS TESTS


def test_instance_details_service_returns_expected_fields(
    aws_instance_response,
):
    with patch("app.services.aws_service.boto3.client") as mock_client:
        mock_client.return_value.describe_instances.return_value = (
            aws_instance_response
        )

        result = get_ec2_instance_details(
            "i-12345678",
            region="ap-south-1",
        )

    assert result["instance_id"] == "i-12345678"
    assert result["name"] == "AETHER-Test"
    assert result["instance_type"] == "t3.micro"
    assert result["state"] == "running"
    assert result["availability_zone"] == "ap-south-1a"
    assert result["private_ip_address"] == "10.0.1.10"
    assert result["public_ip_address"] == "203.0.113.10"
    assert result["vpc_id"] == "vpc-12345678"
    assert result["subnet_id"] == "subnet-12345678"
    assert result["architecture"] == "x86_64"
    assert result["security_groups"][0]["group_id"] == "sg-12345678"
    assert result["tags"]["Environment"] == "Development"

    mock_client.assert_called_once_with(
        "ec2",
        region_name="ap-south-1",
    )


def test_instance_details_service_returns_none_when_empty():
    with patch("app.services.aws_service.boto3.client") as mock_client:
        mock_client.return_value.describe_instances.return_value = {
            "Reservations": []
        }

        result = get_ec2_instance_details("i-12345678")

    assert result is None


def test_instance_details_endpoint_returns_details(
    client,
    aws_instance_response,
):
    with patch(
        "app.api.resources.get_ec2_instance_details",
        return_value={
            "instance_id": "i-12345678",
            "name": "AETHER-Test",
            "state": "running",
        },
    ) as mocked_details:
        response = client.get(
            "/api/v1/resources/aws/ec2/i-12345678",
            params={"region": "ap-south-1"},
        )

    assert response.status_code == 200
    assert response.json()["region"] == "ap-south-1"
    assert response.json()["instance"]["name"] == "AETHER-Test"

    mocked_details.assert_called_once_with(
        instance_id="i-12345678",
        region="ap-south-1",
    )


def test_instance_details_endpoint_returns_404_when_missing(client):
    with patch(
        "app.api.resources.get_ec2_instance_details",
        return_value=None,
    ):
        response = client.get(
            "/api/v1/resources/aws/ec2/i-12345678"
        )

    assert response.status_code == 404


def test_instance_details_endpoint_rejects_invalid_id(client):
    response = client.get(
        "/api/v1/resources/aws/ec2/not-an-instance"
    )

    assert response.status_code == 422


def test_instance_details_endpoint_maps_not_found_aws_error(client):
    error = ClientError(
        {
            "Error": {
                "Code": "InvalidInstanceID.NotFound",
                "Message": "Instance not found",
            }
        },
        "DescribeInstances",
    )

    with patch(
        "app.api.resources.get_ec2_instance_details",
        side_effect=error,
    ):
        response = client.get(
            "/api/v1/resources/aws/ec2/i-12345678"
        )

    assert response.status_code == 404


def test_instance_details_endpoint_maps_access_denied(client):
    error = ClientError(
        {
            "Error": {
                "Code": "UnauthorizedOperation",
                "Message": "Not authorized",
            }
        },
        "DescribeInstances",
    )

    with patch(
        "app.api.resources.get_ec2_instance_details",
        side_effect=error,
    ):
        response = client.get(
            "/api/v1/resources/aws/ec2/i-12345678"
        )

    assert response.status_code == 403


# DAY 20: EC2 INSTANCE STATUS SERVICE TESTS


def test_instance_status_service_returns_expected_fields(
    aws_status_response,
):
    with patch("app.services.aws_service.boto3.client") as mock_client:
        mock_client.return_value.describe_instance_status.return_value = (
            aws_status_response
        )

        result = get_ec2_instance_status(
            "i-12345678",
            region="ap-south-1",
        )

    assert result["instance_id"] == "i-12345678"
    assert result["availability_zone"] == "ap-south-1a"
    assert result["instance_state"]["name"] == "running"

    assert result["system_status"]["status"] == "ok"
    assert result["system_status"]["details"][0]["status"] == "passed"

    assert result["instance_status"]["status"] == "impaired"
    assert result["instance_status"]["details"][0]["status"] == "failed"

    assert result["events"][0]["code"] == "system-maintenance"
    assert result["events"][0]["not_before"] == (
        "2026-12-10T00:00:00+00:00"
    )

    mock_client.assert_called_once_with(
        "ec2",
        region_name="ap-south-1",
    )

    mock_client.return_value.describe_instance_status.assert_called_once_with(
        InstanceIds=["i-12345678"],
        IncludeAllInstances=True,
    )


def test_instance_status_service_returns_none_when_empty():
    with patch("app.services.aws_service.boto3.client") as mock_client:
        mock_client.return_value.describe_instance_status.return_value = {
            "InstanceStatuses": []
        }

        result = get_ec2_instance_status("i-12345678")

    assert result is None


# DAY 20: EC2 INSTANCE STATUS API TESTS


def test_instance_status_endpoint_returns_status(
    client,
    aws_status_response,
):
    expected_status = {
        "instance_id": "i-12345678",
        "availability_zone": "ap-south-1a",
        "instance_state": {
            "code": 16,
            "name": "running",
        },
        "system_status": {
            "status": "ok",
            "details": [
                {"name": "reachability", "status": "passed"}
            ],
        },
        "instance_status": {
            "status": "impaired",
            "details": [
                {"name": "reachability", "status": "failed"}
            ],
        },
        "events": [],
    }

    with patch(
        "app.api.resources.get_ec2_instance_status",
        return_value=expected_status,
    ) as mocked_status:
        response = client.get(
            "/api/v1/resources/aws/ec2/i-12345678/status",
            params={"region": "ap-south-1"},
        )

    assert response.status_code == 200

    body = response.json()

    assert body["cloud_provider"] == "AWS"
    assert body["service"] == "EC2"
    assert body["region"] == "ap-south-1"
    assert body["instance_status"]["system_status"]["status"] == "ok"
    assert body["instance_status"]["instance_status"]["status"] == "impaired"

    mocked_status.assert_called_once_with(
        instance_id="i-12345678",
        region="ap-south-1",
    )


def test_instance_status_endpoint_returns_404_when_missing(client):
    with patch(
        "app.api.resources.get_ec2_instance_status",
        return_value=None,
    ):
        response = client.get(
            "/api/v1/resources/aws/ec2/i-12345678/status"
        )

    assert response.status_code == 404


def test_instance_status_endpoint_rejects_invalid_id(client):
    response = client.get(
        "/api/v1/resources/aws/ec2/not-an-instance/status"
    )

    assert response.status_code == 422


def test_instance_status_endpoint_maps_not_found_aws_error(client):
    error = ClientError(
        {
            "Error": {
                "Code": "InvalidInstanceID.NotFound",
                "Message": "Instance not found",
            }
        },
        "DescribeInstanceStatus",
    )

    with patch(
        "app.api.resources.get_ec2_instance_status",
        side_effect=error,
    ):
        response = client.get(
            "/api/v1/resources/aws/ec2/i-12345678/status"
        )

    assert response.status_code == 404


def test_instance_status_endpoint_maps_access_denied(client):
    error = ClientError(
        {
            "Error": {
                "Code": "UnauthorizedOperation",
                "Message": "Not authorized",
            }
        },
        "DescribeInstanceStatus",
    )

    with patch(
        "app.api.resources.get_ec2_instance_status",
        side_effect=error,
    ):
        response = client.get(
            "/api/v1/resources/aws/ec2/i-12345678/status"
        )

    assert response.status_code == 403


def test_instance_status_endpoint_requires_authentication():
    test_app = create_app(initialize_database=False)

    with TestClient(test_app) as unauthenticated_client:
        response = unauthenticated_client.get(
            "/api/v1/resources/aws/ec2/i-12345678/status"
        )

    assert response.status_code == 401


# DAY 21: EC2 CLOUDWATCH MULTI-METRIC API TESTS


def test_ec2_metrics_endpoint_returns_basic_monitoring_metrics(client):
    expected_metrics = {
        "cpu_utilization": [
            {
                "timestamp": "2026-12-09T10:00:00+00:00",
                "value": 25.5,
                "unit": "Percent",
            }
        ],
        "network_in": [],
        "network_out": [],
        "status_check_failed": [],
        "status_check_failed_instance": [],
        "status_check_failed_system": [],
    }

    with patch(
        "app.api.resources.get_ec2_instance_details",
        return_value={
            "instance_id": "i-12345678",
            "monitoring_state": "disabled",
        },
    ), patch(
        "app.api.resources.get_ec2_cloudwatch_metrics",
        return_value={"metrics": expected_metrics},
    ) as mocked_metrics:

        response = client.get(
            "/api/v1/resources/aws/ec2/i-12345678/metrics",
            params={
                "region": "ap-south-1",
                "hours": 1,
            },
        )

    assert response.status_code == 200

    body = response.json()

    assert body["cloud_provider"] == "AWS"
    assert body["service"] == "EC2"
    assert body["instance_id"] == "i-12345678"
    assert body["region"] == "ap-south-1"

    assert body["monitoring"]["state"] == "disabled"
    assert body["monitoring"]["detailed_monitoring"] is False
    assert body["monitoring"]["metric_period_seconds"] == 300

    assert body["metrics"]["cpu_utilization"][0]["value"] == 25.5
    assert body["total_datapoints"]["cpu_utilization"] == 1

    mocked_metrics.assert_called_once_with(
        instance_id="i-12345678",
        region="ap-south-1",
        hours=1,
        period=300,
    )


def test_ec2_metrics_endpoint_uses_detailed_monitoring_period(client):
    with patch(
        "app.api.resources.get_ec2_instance_details",
        return_value={
            "instance_id": "i-12345678",
            "monitoring_state": "enabled",
        },
    ), patch(
        "app.api.resources.get_ec2_cloudwatch_metrics",
        return_value={"metrics": {}},
    ) as mocked_metrics:

        response = client.get(
            "/api/v1/resources/aws/ec2/i-12345678/metrics",
            params={"region": "ap-south-1"},
        )

    assert response.status_code == 200

    body = response.json()

    assert body["monitoring"]["state"] == "enabled"
    assert body["monitoring"]["detailed_monitoring"] is True
    assert body["monitoring"]["metric_period_seconds"] == 60

    mocked_metrics.assert_called_once_with(
        instance_id="i-12345678",
        region="ap-south-1",
        hours=1,
        period=60,
    )


def test_ec2_metrics_endpoint_returns_404_when_instance_missing(client):
    with patch(
        "app.api.resources.get_ec2_instance_details",
        return_value=None,
    ):
        response = client.get(
            "/api/v1/resources/aws/ec2/i-12345678/metrics"
        )

    assert response.status_code == 404


def test_ec2_metrics_endpoint_rejects_invalid_instance_id(client):
    response = client.get(
        "/api/v1/resources/aws/ec2/not-an-instance/metrics"
    )

    assert response.status_code == 422


def test_ec2_metrics_endpoint_maps_access_denied(client):
    error = ClientError(
        {
            "Error": {
                "Code": "UnauthorizedOperation",
                "Message": "Not authorized",
            }
        },
        "DescribeInstances",
    )

    with patch(
        "app.api.resources.get_ec2_instance_details",
        side_effect=error,
    ):
        response = client.get(
            "/api/v1/resources/aws/ec2/i-12345678/metrics"
        )

    assert response.status_code == 403


def test_ec2_metrics_endpoint_rejects_invalid_hours(client):
    response = client.get(
        "/api/v1/resources/aws/ec2/i-12345678/metrics",
        params={"hours": 25},
    )

    assert response.status_code == 422


def test_ec2_metrics_endpoint_requires_authentication():
    test_app = create_app(initialize_database=False)

    with TestClient(test_app) as unauthenticated_client:
        response = unauthenticated_client.get(
            "/api/v1/resources/aws/ec2/i-12345678/metrics"
        )

    assert response.status_code == 401
