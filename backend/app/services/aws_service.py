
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


def get_ec2_cloudwatch_metrics(
    instance_id: str,
    region: str = "us-east-1",
    hours: int = 1,
    period: int = 300,
) -> dict:
    """
    Retrieve multiple EC2 CloudWatch metrics.

    Basic monitoring generally provides five-minute metrics.
    Detailed monitoring can provide one-minute metrics.

    The caller should pass period=60 when detailed monitoring
    is enabled, otherwise period=300.
    """
    if hours < 1 or hours > 24:
        raise ValueError("hours must be between 1 and 24")

    if period not in (60, 300):
        raise ValueError("period must be either 60 or 300 seconds")

    cloudwatch = boto3.client("cloudwatch", region_name=region)

    end_time = datetime.now(timezone.utc)
    start_time = end_time - timedelta(hours=hours)

    metric_definitions = {
        "cpu_utilization": {
            "metric_name": "CPUUtilization",
            "statistic": "Average",
            "unit": "Percent",
        },
        "network_in": {
            "metric_name": "NetworkIn",
            "statistic": "Sum",
            "unit": "Bytes",
        },
        "network_out": {
            "metric_name": "NetworkOut",
            "statistic": "Sum",
            "unit": "Bytes",
        },
        "status_check_failed": {
            "metric_name": "StatusCheckFailed",
            "statistic": "Maximum",
            "unit": "Count",
        },
        "status_check_failed_instance": {
            "metric_name": "StatusCheckFailed_Instance",
            "statistic": "Maximum",
            "unit": "Count",
        },
        "status_check_failed_system": {
            "metric_name": "StatusCheckFailed_System",
            "statistic": "Maximum",
            "unit": "Count",
        },
    }

    queries = [
        {
            "Id": metric_id,
            "MetricStat": {
                "Metric": {
                    "Namespace": "AWS/EC2",
                    "MetricName": definition["metric_name"],
                    "Dimensions": [
                        {
                            "Name": "InstanceId",
                            "Value": instance_id,
                        }
                    ],
                },
                "Period": period,
                "Stat": definition["statistic"],
            },
            "ReturnData": True,
        }
        for metric_id, definition in metric_definitions.items()
    ]

    results = {
        metric_id: []
        for metric_id in metric_definitions
    }

    request = {
        "MetricDataQueries": queries,
        "StartTime": start_time,
        "EndTime": end_time,
        "ScanBy": "TimestampAscending",
    }

    while True:
        response = cloudwatch.get_metric_data(**request)

        for result in response.get("MetricDataResults", []):
            metric_id = result.get("Id")

            if metric_id not in metric_definitions:
                continue

            definition = metric_definitions[metric_id]

            for timestamp, value in zip(
                result.get("Timestamps", []),
                result.get("Values", []),
            ):
                results[metric_id].append({
                    "timestamp": timestamp.isoformat(),
                    "value": value,
                    "unit": definition["unit"],
                })

        next_token = response.get("NextToken")

        if not next_token:
            break

        request["NextToken"] = next_token

    for metric_id in results:
        results[metric_id].sort(
            key=lambda point: point["timestamp"]
        )

    return {
        "instance_id": instance_id,
        "region": region,
        "period_seconds": period,
        "time_range_hours": hours,
        "metrics": results,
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
