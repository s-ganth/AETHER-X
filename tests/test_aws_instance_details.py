
from datetime import datetime, timezone
from unittest.mock import patch

import pytest
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient

from app.api.auth import get_current_user
from app.main import create_app
from app.services.aws_service import get_ec2_instance_details


@pytest.fixture()
def client():
    test_app = create_app(initialize_database=False)
    test_app.dependency_overrides[get_current_user] = (
        lambda: {"sub": "day19-test-user"}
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
