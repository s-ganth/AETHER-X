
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
    get_ec2_cpu_utilization,
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/v1/resources",
    tags=["Cloud Resources"],
    dependencies=[Depends(get_current_user)],
)


def _raise_aws_http_error(
    exc: Exception,
    operation: str,
    fallback_detail: str | None = None,
) -> None:
    """Translate AWS SDK failures into safe HTTP responses."""

    if isinstance(exc, ClientError):
        error_code = exc.response.get("Error", {}).get(
            "Code",
            "Unknown",
        )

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
                detail=(
                    f"AWS permission denied while attempting to {operation}."
                ),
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
            or (
                f"Unable to {operation}. "
                "Check AWS connectivity and permissions."
            )
        ),
    ) from exc


# READ: Get all resources with optional filters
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


# AWS: List regions enabled for this AWS account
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
        _raise_aws_http_error(
            exc,
            "retrieve available AWS regions",
        )

    except Exception as exc:
        _raise_aws_http_error(
            exc,
            "retrieve available AWS regions",
        )


# AWS: Discover EC2 instances in the selected region
@router.get("/aws/ec2")
def get_aws_ec2_instances(
    region: str = Query(
        default="us-east-1",
        min_length=3,
        max_length=32,
    ),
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
        _raise_aws_http_error(
            exc,
            "retrieve AWS EC2 instances",
        )

    except Exception as exc:
        _raise_aws_http_error(
            exc,
            "retrieve AWS EC2 instances",
        )


# AWS: Get EC2 CPU utilization in the selected region
@router.get("/aws/ec2/{instance_id}/cpu")
def get_aws_ec2_cpu_metrics(
    instance_id: str,
    region: str = Query(
        default="us-east-1",
        min_length=3,
        max_length=32,
    ),
    hours: int = Query(
        default=1,
        ge=1,
        le=24,
    ),
):
    if (
        not instance_id.startswith("i-")
        or len(instance_id) not in (10, 19)
        or any(
            char not in "0123456789abcdef"
            for char in instance_id[2:].lower()
        )
    ):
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
            fallback_detail=(
                "Unable to retrieve EC2 CPU metrics from CloudWatch."
            ),
        )

    except Exception as exc:
        _raise_aws_http_error(
            exc,
            "retrieve EC2 CPU metrics from CloudWatch",
            fallback_detail=(
                "Unable to retrieve EC2 CPU metrics from CloudWatch."
            ),
        )


# READ: Get one resource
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


# CREATE: Add a resource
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


# UPDATE: Update resource details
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


# DELETE: Remove a resource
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
