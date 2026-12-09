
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
    """Return EC2 instances in the selected AWS region."""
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


def get_ec2_instance_details(
    instance_id: str,
    region: str = "us-east-1",
) -> dict | None:
    """Return detailed information for one EC2 instance."""
    ec2 = boto3.client("ec2", region_name=region)
    response = ec2.describe_instances(InstanceIds=[instance_id])

    reservations = response.get("Reservations", [])

    for reservation in reservations:
        for instance in reservation.get("Instances", []):
            tags = {
                tag["Key"]: tag["Value"]
                for tag in instance.get("Tags", [])
            }

            security_groups = [
                {
                    "group_id": group.get("GroupId"),
                    "group_name": group.get("GroupName"),
                }
                for group in instance.get("SecurityGroups", [])
            ]

            placement = instance.get("Placement", {})
            state = instance.get("State", {})
            monitoring = instance.get("Monitoring", {})

            launch_time = instance.get("LaunchTime")

            return {
                "instance_id": instance.get("InstanceId"),
                "name": tags.get("Name", "Unnamed"),
                "instance_type": instance.get("InstanceType"),
                "state": state.get("Name"),
                "availability_zone": placement.get("AvailabilityZone"),
                "launch_time": (
                    launch_time.isoformat() if launch_time else None
                ),
                "private_ip_address": instance.get("PrivateIpAddress"),
                "public_ip_address": instance.get("PublicIpAddress"),
                "private_dns_name": instance.get("PrivateDnsName"),
                "public_dns_name": instance.get("PublicDnsName"),
                "vpc_id": instance.get("VpcId"),
                "subnet_id": instance.get("SubnetId"),
                "platform": instance.get("Platform"),
                "platform_details": instance.get("PlatformDetails"),
                "architecture": instance.get("Architecture"),
                "key_name": instance.get("KeyName"),
                "monitoring_state": monitoring.get("State"),
                "root_device_type": instance.get("RootDeviceType"),
                "root_device_name": instance.get("RootDeviceName"),
                "security_groups": security_groups,
                "tags": tags,
            }

    return None


def get_ec2_instance_status(
    instance_id: str,
    region: str = "us-east-1",
) -> dict | None:
    """Retrieve EC2 system and instance status checks."""
    ec2 = boto3.client("ec2", region_name=region)

    response = ec2.describe_instance_status(
        InstanceIds=[instance_id],
        IncludeAllInstances=True,
    )

    status_items = response.get("InstanceStatuses", [])

    if not status_items:
        return None

    item = status_items[0]

    def extract_status(status_data: dict) -> dict:
        return {
            "status": status_data.get("Status", "unknown"),
            "details": [
                {
                    "name": detail.get("Name"),
                    "status": detail.get("Status"),
                }
                for detail in status_data.get("Details", [])
            ],
        }

    instance_state = item.get("InstanceState", {})
    events = [
        {
            "code": event.get("Code"),
            "description": event.get("Description"),
            "not_before": (
                event["NotBefore"].isoformat()
                if event.get("NotBefore")
                else None
            ),
            "not_after": (
                event["NotAfter"].isoformat()
                if event.get("NotAfter")
                else None
            ),
        }
        for event in item.get("Events", [])
    ]

    return {
        "instance_id": item.get("InstanceId"),
        "availability_zone": item.get("AvailabilityZone"),
        "instance_state": {
            "code": instance_state.get("Code"),
            "name": instance_state.get("Name"),
        },
        "system_status": extract_status(
            item.get("SystemStatus", {})
        ),
        "instance_status": extract_status(
            item.get("InstanceStatus", {})
        ),
        "events": events,
    }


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
