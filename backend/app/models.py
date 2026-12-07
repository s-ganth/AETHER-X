
from sqlalchemy import String, Float
from sqlalchemy.orm import Mapped, mapped_column

from app.database import Base


class ResourceDB(Base):
    __tablename__ = "cloud_resources"

    id: Mapped[int] = mapped_column(
        primary_key=True,
        index=True
    )

    resource_id: Mapped[str] = mapped_column(
        String(50),
        unique=True,
        index=True
    )

    resource_name: Mapped[str] = mapped_column(String(150))
    resource_type: Mapped[str] = mapped_column(String(20))
    region: Mapped[str] = mapped_column(String(50))
    status: Mapped[str] = mapped_column(String(20))
    cpu_usage: Mapped[float] = mapped_column(Float)
