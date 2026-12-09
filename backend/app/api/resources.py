
import logging

from botocore.exceptions import BotoCoreError, ClientError
from fastapi import APIRouter, HTTPException, Query, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import ResourceDB
from app.schemas import CloudResource, ResourceUpdate
from app.api.auth import get_current_user
from app.services.aws_service import (
    list_available_regions,
    list_ec2_instances,
    get_ec2_instance_details,
    get_ec2_instance_status,
    get_ec2_cpu_utilization,
    get_ec2_cloudwatch_metrics,
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/resources",
    tags=["Cloud Resources"],
    dependencies=[Depends(get_current_user)],
)


def _is_valid_instance_id(instance_id: str) -> bool:
    return (
        instance_id.startswith("i-")
        and len(instance_id) in (10, 19)
        and all(
            char in "0123456789abcdef"
            for char in instance_id[2:].lower()
        )
    )


def _raise_aws_http_error(
    exc: Exception,
    operation: str,
    fallback_detail: str | None = None,
) -> None:
    """Translate AWS SDK failures into safe HTTP responses."""
    if isinstance(exc, ClientError):
        error_code = exc.response.get("Error", {}).get("Code", "Unknown")

        logger.warning(
            "AWS %s failed with error code %s",
            operation,
            error_code,
        )

        if error_code in {
            "AccessDenied",
            "AccessDeniedException",
            "UnauthorizedOperation",
        }:
            raise HTTPException(
                status_code=403,
                detail=f"AWS permission denied while attempting to {operation}.",
            ) from exc

        if error_code in {
            "InvalidRegion",
            "InvalidParameterValue",
            "InvalidParameter",
        }:
            raise HTTPException(
                status_code=422,
                detail="The requested AWS region or parameter is invalid.",
            ) from exc

    logger.exception("AWS %s failed", operation)

    raise HTTPException(
        status_code=502,
        detail=(
            fallback_detail
            or f"Unable to {operation}. Check AWS connectivity and permissions."
        ),
    ) from exc


# READ: Get all registered resources
@router.get("/")
def get_resources(
    min_cpu: float | None = Query(default=None, ge=0, le=100),
    status: str | None = Query(default=None),
    db: Session = Depends(get_db),
):
    query = db.query(ResourceDB)

    if min_cpu is not None:
        query = query.filter(ResourceDB.cpu_usage >= min_cpu)

    if status is not None:
        query = query.filter(ResourceDB.status == status.lower())

    results = query.all()

    return {
        "total": len(results),
        "resources": [
            CloudResource.model_validate(resource).model_dump()
            for resource in results
        ],
    }


# AWS: List enabled regions
@router.get("/aws/regions")
def get_aws_regions():
    try:
        regions = list_available_regions()

        return {
            "cloud_provider": "AWS",
            "total": len(regions),
            "regions": regions,
        }

    except (ClientError, BotoCoreError) as exc:
        _raise_aws_http_error(exc, "retrieve available AWS regions")
    except Exception as exc:
        _raise_aws_http_error(exc, "retrieve available AWS regions")


# AWS: List EC2 instances in a region
@router.get("/aws/ec2")
def get_aws_ec2_instances(
    region: str = Query(default="us-east-1", min_length=3, max_length=32),
):
    try:
        instances = list_ec2_instances(region=region)

        return {
            "cloud_provider": "AWS",
            "service": "EC2",
            "region": region,
            "total": len(instances),
            "instances": instances,
        }

    except (ClientError, BotoCoreError) as exc:
        _raise_aws_http_error(exc, "retrieve AWS EC2 instances")
    except Exception as exc:
        _raise_aws_http_error(exc, "retrieve AWS EC2 instances")


# AWS: Get multiple EC2 CloudWatch metrics
@router.get("/aws/ec2/{instance_id}/metrics")
def get_aws_ec2_cloudwatch_metrics(
    instance_id: str,
    region: str = Query(default="us-east-1", min_length=3, max_length=32),
    hours: int = Query(default=1, ge=1, le=24),
):
    if not _is_valid_instance_id(instance_id):
        raise HTTPException(
            status_code=422,
            detail="Invalid EC2 instance ID.",
        )

    try:
        # Retrieve instance configuration to identify monitoring mode.
        instance = get_ec2_instance_details(
            instance_id=instance_id,
            region=region,
        )

        if instance is None:
            raise HTTPException(
                status_code=404,
                detail="EC2 instance not found in the requested region.",
            )

        monitoring_state = instance.get("monitoring_state")

        # Use a conservative fallback when monitoring configuration
        # cannot be determined.
        detailed_monitoring = monitoring_state == "enabled"
        metric_period = 60 if detailed_monitoring else 300

        metrics = get_ec2_cloudwatch_metrics(
            instance_id=instance_id,
            region=region,
            hours=hours,
            period=metric_period,
        )

        return {
            "cloud_provider": "AWS",
            "service": "EC2",
            "instance_id": instance_id,
            "region": region,
            "monitoring": {
                "state": monitoring_state or "unknown",
                "detailed_monitoring": detailed_monitoring,
                "metric_period_seconds": metric_period,
            },
            "hours": hours,
            "metrics": metrics["metrics"],
            "total_datapoints": {
                metric_name: len(datapoints)
                for metric_name, datapoints in metrics["metrics"].items()
            },
        }

    except HTTPException:
        raise
    except ClientError as exc:
        error_code = exc.response.get("Error", {}).get("Code", "Unknown")

        if error_code == "InvalidInstanceID.NotFound":
            raise HTTPException(
                status_code=404,
                detail="EC2 instance not found in the requested region.",
            ) from exc

        _raise_aws_http_error(
            exc,
            "retrieve EC2 CloudWatch metrics",
            fallback_detail="Unable to retrieve EC2 CloudWatch metrics.",
        )
    except BotoCoreError as exc:
        _raise_aws_http_error(
            exc,
            "retrieve EC2 CloudWatch metrics",
            fallback_detail="Unable to retrieve EC2 CloudWatch metrics.",
        )
    except Exception as exc:
        _raise_aws_http_error(
            exc,
            "retrieve EC2 CloudWatch metrics",
            fallback_detail="Unable to retrieve EC2 CloudWatch metrics.",
        )


# AWS: Get EC2 status checks
@router.get("/aws/ec2/{instance_id}/status")
def get_aws_ec2_instance_status(
    instance_id: str,
    region: str = Query(default="us-east-1", min_length=3, max_length=32),
):
    if not _is_valid_instance_id(instance_id):
        raise HTTPException(
            status_code=422,
            detail="Invalid EC2 instance ID.",
        )

    try:
        status = get_ec2_instance_status(
            instance_id=instance_id,
            region=region,
        )

        if status is None:
            raise HTTPException(
                status_code=404,
                detail="EC2 instance status not found in the requested region.",
            )

        return {
            "cloud_provider": "AWS",
            "service": "EC2",
            "region": region,
            "instance_status": status,
        }

    except HTTPException:
        raise
    except ClientError as exc:
        error_code = exc.response.get("Error", {}).get("Code", "Unknown")

        if error_code == "InvalidInstanceID.NotFound":
            raise HTTPException(
                status_code=404,
                detail="EC2 instance not found in the requested region.",
            ) from exc

        _raise_aws_http_error(
            exc,
            "retrieve EC2 instance status checks",
        )
    except BotoCoreError as exc:
        _raise_aws_http_error(
            exc,
            "retrieve EC2 instance status checks",
        )
    except Exception as exc:
        _raise_aws_http_error(
            exc,
            "retrieve EC2 instance status checks",
        )


# AWS: Get detailed information about one EC2 instance
@router.get("/aws/ec2/{instance_id}")
def get_aws_ec2_instance_details(
    instance_id: str,
    region: str = Query(default="us-east-1", min_length=3, max_length=32),
):
    if not _is_valid_instance_id(instance_id):
        raise HTTPException(
            status_code=422,
            detail="Invalid EC2 instance ID.",
        )

    try:
        details = get_ec2_instance_details(
            instance_id=instance_id,
            region=region,
        )

        if details is None:
            raise HTTPException(
                status_code=404,
                detail="EC2 instance not found in the requested region.",
            )

        return {
            "cloud_provider": "AWS",
            "service": "EC2",
            "region": region,
            "instance": details,
        }

    except HTTPException:
        raise
    except ClientError as exc:
        error_code = exc.response.get("Error", {}).get("Code", "Unknown")

        if error_code == "InvalidInstanceID.NotFound":
            raise HTTPException(
                status_code=404,
                detail="EC2 instance not found in the requested region.",
            ) from exc

        _raise_aws_http_error(exc, "retrieve EC2 instance details")
    except BotoCoreError as exc:
        _raise_aws_http_error(exc, "retrieve EC2 instance details")
    except Exception as exc:
        _raise_aws_http_error(exc, "retrieve EC2 instance details")


# AWS: Get EC2 CPU utilization
@router.get("/aws/ec2/{instance_id}/cpu")
def get_aws_ec2_cpu_metrics(
    instance_id: str,
    region: str = Query(default="us-east-1", min_length=3, max_length=32),
    hours: int = Query(default=1, ge=1, le=24),
):
    if not _is_valid_instance_id(instance_id):
        raise HTTPException(
            status_code=422,
            detail="Invalid EC2 instance ID.",
        )

    try:
        datapoints = get_ec2_cpu_utilization(
            instance_id=instance_id,
            region=region,
            hours=hours,
        )

        return {
            "cloud_provider": "AWS",
            "service": "EC2",
            "instance_id": instance_id,
            "region": region,
            "metric": "CPUUtilization",
            "hours": hours,
            "total_datapoints": len(datapoints),
            "datapoints": datapoints,
        }

    except (ClientError, BotoCoreError) as exc:
        _raise_aws_http_error(
            exc,
            "retrieve EC2 CPU metrics from CloudWatch",
            fallback_detail="Unable to retrieve EC2 CPU metrics from CloudWatch.",
        )
    except Exception as exc:
        _raise_aws_http_error(
            exc,
            "retrieve EC2 CPU metrics from CloudWatch",
            fallback_detail="Unable to retrieve EC2 CPU metrics from CloudWatch.",
        )


# READ: Get one registered resource
@router.get("/{resource_id}")
def get_resource(
    resource_id: str,
    db: Session = Depends(get_db),
):
    resource = db.query(ResourceDB).filter(
        ResourceDB.resource_id == resource_id
    ).first()

    if resource is None:
        raise HTTPException(
            status_code=404,
            detail="Cloud resource not found",
        )

    return CloudResource.model_validate(resource)


# CREATE: Add a registered resource
@router.post("/", status_code=201)
def create_resource(
    resource: CloudResource,
    db: Session = Depends(get_db),
):
    existing = db.query(ResourceDB).filter(
        ResourceDB.resource_id == resource.resource_id
    ).first()

    if existing:
        raise HTTPException(
            status_code=409,
            detail="Resource already exists",
        )

    new_resource = ResourceDB(**resource.model_dump())

    db.add(new_resource)
    db.commit()
    db.refresh(new_resource)

    return {
        "message": "Resource created successfully",
        "resource": CloudResource.model_validate(new_resource),
    }


# UPDATE: Update registered resource
@router.put("/{resource_id}")
def update_resource(
    resource_id: str,
    updated_data: ResourceUpdate,
    db: Session = Depends(get_db),
):
    resource = db.query(ResourceDB).filter(
        ResourceDB.resource_id == resource_id
    ).first()

    if resource is None:
        raise HTTPException(
            status_code=404,
            detail="Cloud resource not found",
        )

    for key, value in updated_data.model_dump().items():
        setattr(resource, key, value)

    db.commit()
    db.refresh(resource)

    return {
        "message": "Resource updated successfully",
        "resource": CloudResource.model_validate(resource),
    }


# DELETE: Remove a registered resource
@router.delete("/{resource_id}")
def delete_resource(
    resource_id: str,
    db: Session = Depends(get_db),
):
    resource = db.query(ResourceDB).filter(
        ResourceDB.resource_id == resource_id
    ).first()

    if resource is None:
        raise HTTPException(
            status_code=404,
            detail="Cloud resource not found",
        )

    deleted_resource = CloudResource.model_validate(resource)

    db.delete(resource)
    db.commit()

    return {
        "message": "Resource deleted successfully",
        "resource": deleted_resource,
    }
