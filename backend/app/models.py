"""SQLModel ORM tables for JalanSiaga."""

from datetime import date, datetime, timezone
from typing import Optional

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, Relationship, SQLModel


def utcnow() -> datetime:
    """Return a timezone-aware UTC timestamp compatible with SQLModel UTCDateTime."""
    return datetime.now(timezone.utc)


class Report(SQLModel, table=True):
    """Citizen road damage report with AI detection and maintenance priority state."""

    __tablename__ = "reports"

    id: Optional[int] = Field(default=None, primary_key=True)
    tracking_code: str = Field(index=True, unique=True, max_length=32)
    reporter_name: Optional[str] = Field(default=None, max_length=120)
    image_path: str = Field(max_length=512)
    image_width: int
    image_height: int
    latitude: float
    longitude: float
    address: str = Field(max_length=500)
    traffic_level: str = Field(default="sedang", max_length=16)
    status: str = Field(default="pending_verification", index=True, max_length=32)
    ai_severity: str = Field(default="sedang", max_length=16)
    verified_severity: Optional[str] = Field(default=None, max_length=16)
    priority_score: float = Field(default=0.0, index=True)
    priority_tier: str = Field(default="rendah", index=True, max_length=16)
    officer_notes: Optional[str] = Field(default=None)
    next_inspection_date: Optional[date] = Field(default=None)
    created_at: datetime = Field(default_factory=utcnow, index=True)
    updated_at: Optional[datetime] = Field(default=None)
    verified_at: Optional[datetime] = Field(default=None)
    resolved_at: Optional[datetime] = Field(default=None)
    is_sample: bool = Field(default=False, index=True)

    detections: list["Detection"] = Relationship(
        back_populates="report",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
    inspections: list["Inspection"] = Relationship(
        back_populates="report",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )


class Detection(SQLModel, table=True):
    """Individual road damage bounding-box detection (AI-generated or officer-added)."""

    __tablename__ = "detections"

    id: Optional[int] = Field(default=None, primary_key=True)
    report_id: int = Field(foreign_key="reports.id", index=True)
    source: str = Field(default="ai", max_length=16)
    damage_class: str = Field(max_length=8)
    confidence: float = Field(default=1.0)
    x1: float
    y1: float
    x2: float
    y2: float
    status: str = Field(default="active", max_length=16)

    report: Optional[Report] = Relationship(back_populates="detections")


class Inspection(SQLModel, table=True):
    """Scheduled or completed follow-up road inspection record."""

    __tablename__ = "inspections"

    id: Optional[int] = Field(default=None, primary_key=True)
    report_id: int = Field(foreign_key="reports.id", index=True)
    scheduled_date: date = Field(index=True)
    completed_date: Optional[date] = Field(default=None)
    condition_status: Optional[str] = Field(default=None, max_length=16)
    followup_image_path: Optional[str] = Field(default=None, max_length=512)
    inspector_name: Optional[str] = Field(default=None, max_length=120)
    notes: Optional[str] = Field(default=None)

    report: Optional[Report] = Relationship(back_populates="inspections")


class PriorityConfig(SQLModel, table=True):
    """Singleton configurable weights for the maintenance priority formula."""

    __tablename__ = "priority_config"
    __table_args__ = (UniqueConstraint("id", name="uq_priority_config_id"),)

    id: int = Field(default=1, primary_key=True)
    weight_severity: float = Field(default=0.50)
    weight_traffic: float = Field(default=0.30)
    weight_age: float = Field(default=0.20)
    age_cap_days: int = Field(default=30)
    updated_at: datetime = Field(default_factory=utcnow)
