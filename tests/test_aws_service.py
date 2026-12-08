
from datetime import datetime, timezone
from unittest.mock import MagicMock, patch

from app.services.aws_service import list_ec2_instances


@patch("app.services.aws_service.boto3.client")
def test_list_ec2_instances_returns_instance_details(mock_boto_client):
    mock_ec2 = MagicMock()
    mock_boto_client.return_value = mock_ec2

    mock_ec2.get_paginator.return_value.paginate.return_value = [
        {
            "Reservations": [
                {
                    "Instances": [
                        {
                            "InstanceId": "i-test123",
                            "InstanceType": "t3.micro",
                            "State": {"Name": "running"},
                            "Placement": {
                                "AvailabilityZone": "us-east-1a"
                            },
                            "LaunchTime": datetime(
                                2026, 1, 1, tzinfo=timezone.utc
                            ),
                            "Tags": [
                                {"Key": "Name", "Value": "Test Server"}
                            ],
                        }
                    ]
                }
            ]
        }
    ]

    result = list_ec2_instances("us-east-1")

    assert len(result) == 1
    assert result[0]["instance_id"] == "i-test123"
    assert result[0]["name"] == "Test Server"
    assert result[0]["instance_type"] == "t3.micro"
    assert result[0]["state"] == "running"
    assert result[0]["availability_zone"] == "us-east-1a"
    assert result[0]["launch_time"] == "2026-01-01T00:00:00+00:00"

    mock_boto_client.assert_called_once_with(
        "ec2",
        region_name="us-east-1",
    )


@patch("app.services.aws_service.boto3.client")
def test_list_ec2_instances_returns_empty_list(mock_boto_client):
    mock_ec2 = MagicMock()
    mock_boto_client.return_value = mock_ec2
    mock_ec2.get_paginator.return_value.paginate.return_value = []

    result = list_ec2_instances()

    assert result == []
