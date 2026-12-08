
import boto3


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
