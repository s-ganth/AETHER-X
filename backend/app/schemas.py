
from pydantic import BaseModel, Field, ConfigDict
from typing import Literal


class CloudResource(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    resource_id: str
    resource_name: str
    resource_type: Literal["EC2", "S3", "RDS"]
    region: str
    status: Literal["running", "stopped", "warning"]
    cpu_usage: float = Field(ge=0, le=100)


class ResourceUpdate(BaseModel):
    resource_name: str
    resource_type: Literal["EC2", "S3", "RDS"]
    region: str
    status: Literal["running", "stopped", "warning"]
    cpu_usage: float = Field(ge=0, le=100)
