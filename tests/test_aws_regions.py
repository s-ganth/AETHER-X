from unittest.mock import patch

import pytest
from botocore.exceptions import ClientError
from fastapi.testclient import TestClient

from app.api.auth import get_current_user
from app.main import create_app
from app.services.aws_service import list_available_regions


def test_list_available_regions_returns_sorted_region_names():
    with patch("app.services.aws_service.boto3.client") as mock_client:
        mock_client.return_value.describe_regions.return_value = {
            "Regions": [
                {"RegionName": "us-west-2"},
                {"RegionName": "ap-south-1"},
                {"RegionName": "us-east-1"},
            ]
        }

        result = list_available_regions()

    assert result == [
        "ap-south-1",
        "us-east-1",
        "us-west-2",
    ]

    mock_client.assert_called_once_with(
        "ec2",
        region_name="us-east-1",
    )


@pytest.fixture()
def client():
    test_app = create_app(initialize_database=False)

    test_app.dependency_overrides[get_current_user] = (
        lambda: {"sub": "day18-test-user"}
    )

    with TestClient(test_app) as test_client:
        yield test_client


def test_regions_endpoint_returns_enabled_regions(client):
    with patch(
        "app.api.resources.list_available_regions",
        return_value=["ap-south-1", "us-east-1"],
    ):
        response = client.get(
            "/api/v1/resources/aws/regions"
        )

    assert response.status_code == 200

    assert response.json() == {
        "cloud_provider": "AWS",
        "total": 2,
        "regions": [
            "ap-south-1",
            "us-east-1",
        ],
    }


def test_regions_endpoint_maps_access_denied_to_403(client):
    error = ClientError(
        {
            "Error": {
                "Code": "UnauthorizedOperation",
                "Message": "Not authorized",
            }
        },
        "DescribeRegions",
    )

    with patch(
        "app.api.resources.list_available_regions",
        side_effect=error,
    ):
        response = client.get(
            "/api/v1/resources/aws/regions"
        )

    assert response.status_code == 403


def test_ec2_discovery_uses_requested_region(client):
    with patch(
        "app.api.resources.list_ec2_instances",
        return_value=[],
    ) as mocked_discovery:
        response = client.get(
            "/api/v1/resources/aws/ec2",
            params={"region": "ap-south-1"},
        )

    assert response.status_code == 200
    assert response.json()["region"] == "ap-south-1"

    mocked_discovery.assert_called_once_with(
        region="ap-south-1"
    )


def test_cpu_metrics_uses_requested_region(client):
    with patch(
        "app.api.resources.get_ec2_cpu_utilization",
        return_value=[],
    ) as mocked_metrics:
        response = client.get(
            "/api/v1/resources/aws/ec2/i-12345678/cpu",
            params={
                "region": "ap-south-1",
                "hours": 3,
            },
        )

    assert response.status_code == 200
    assert response.json()["region"] == "ap-south-1"
    assert response.json()["hours"] == 3

    mocked_metrics.assert_called_once_with(
        instance_id="i-12345678",
        region="ap-south-1",
        hours=3,
    )


def test_regions_endpoint_returns_502_for_unexpected_failure(client):
    with patch(
        "app.api.resources.list_available_regions",
        side_effect=RuntimeError("upstream failure"),
    ):
        response = client.get(
            "/api/v1/resources/aws/regions"
        )

    assert response.status_code == 502