import boto3
from datetime import datetime, timedelta, timezone


def list_available_regions(region: str = "us-east-1") -> list[str]:
    """Return AWS regions enabled for the account."""
    ec2 = boto3.client("ec2", region_name=region)
    response = ec2.describe_regions(AllRegions=False)

    return sorted(
        item["RegionName"]
        for item in response.get("Regions", [])
        if item.get("RegionName")
    )


def list_ec2_instances(region: str = "us-east-1") -> list[dict]:
    """Return EC2 instance details using the configured AWS credentials."""
    ec2 = boto3.client("ec2", region_name=region)
    paginator = ec2.get_paginator("describe_instances")

    instances = []

    for page in paginator.paginate():
        for reservation in page.get("Reservations", []):
            for instance in reservation.get("Instances", []):
                tags = {
                    tag["Key"]: tag["Value"]
                    for tag in instance.get("Tags", [])
                }

                instances.append({
                    "instance_id": instance.get("InstanceId"),
                    "name": tags.get("Name", "Unnamed"),
                    "instance_type": instance.get("InstanceType"),
                    "state": instance.get("State", {}).get("Name"),
                    "availability_zone": (
                        instance.get("Placement", {}).get(
                            "AvailabilityZone"
                        )
                    ),
                    "launch_time": (
                        instance["LaunchTime"].isoformat()
                        if instance.get("LaunchTime")
                        else None
                    ),
                })

    return instances


def get_ec2_cpu_utilization(
    instance_id: str,
    region: str = "us-east-1",
    hours: int = 1,
) -> list[dict]:
    """Retrieve EC2 CPU utilization metrics from CloudWatch."""
    if hours < 1 or hours > 24:
        raise ValueError("hours must be between 1 and 24")

    cloudwatch = boto3.client("cloudwatch", region_name=region)

    end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(hours=hours)

    response = cloudwatch.get_metric_statistics(
        Namespace="AWS/EC2",
        MetricName="CPUUtilization",
        Dimensions=[
            {
                "Name": "InstanceId",
                "Value": instance_id,
            }
        ],
        StartTime=start_time,
        EndTime=end_time,
        Period=300,
        Statistics=["Average"],
        Unit="Percent",
    )

    datapoints = sorted(
        response.get("Datapoints", []),
        key=lambda point: point["Timestamp"],
    )

    return [
        {
            "timestamp": point["Timestamp"].isoformat(),
            "cpu_utilization": point["Average"],
            "unit": point.get("Unit", "Percent"),
        }
        for point in datapoints
    ]