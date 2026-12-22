"""Pydantic v2 request and response schemas for the JalanSiaga API."""

from datetime import date, datetime
from typing import Literal, Optional

from pydantic import BaseModel, ConfigDict, Field, model_validator

DamageClass = Literal["D00", "D10", "D20", "D40"]
SeverityLevel = Literal["rendah", "sedang", "berat"]
TrafficLevel = Literal["rendah", "sedang", "tinggi"]
PriorityTier = Literal["kritis", "tinggi", "sedang", "rendah"]
ReportStatus = Literal[
    "pending_verification",
    "verified",
    "scheduled",
    "in_progress",
    "resolved",
    "rejected",
]
ConditionStatus = Literal["membaik", "stabil", "memburuk"]


class HealthResponse(BaseModel):
    status: str
    configured_mode: str
    active_engine: str
    model_path: str
    model_exists: bool
    fallback_reason: Optional[str] = None
    database_ok: bool
    report_count: int


class DetectionInput(BaseModel):
    damage_class: DamageClass
    confidence: float = Field(default=1.0, ge=0.0, le=1.0)
    x1: float = Field(ge=0.0, le=1.0)
    y1: float = Field(ge=0.0, le=1.0)
    x2: float = Field(ge=0.0, le=1.0)
    y2: float = Field(ge=0.0, le=1.0)

    @model_validator(mode="after")
    def _validate_box(self) -> "DetectionInput":
        if self.x2 <= self.x1 or self.y2 <= self.y1:
            raise ValueError("Bounding box requires x2 > x1 and y2 > y1")
        return self


class DetectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    report_id: int
    source: str
    damage_class: DamageClass
    confidence: float
    x1: float
    y1: float
    x2: float
    y2: float
    status: str


class PriorityBreakdownOut(BaseModel):
    score: float
    tier: PriorityTier
    severity_factor: float
    traffic_factor: float
    age_factor: float
    days_elapsed: int
    ai_severity: SeverityLevel
    effective_severity: SeverityLevel


class DetectPreviewResponse(BaseModel):
    engine: str
    inference_ms: float
    image_width: int
    image_height: int
    detections: list[DetectionInput]
    suggested_severity: SeverityLevel
    preview_priority_score: float
    preview_priority_tier: PriorityTier
    severity_factor: float
    weight_severity: float
    weight_traffic: float


class InspectionOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    report_id: int
    scheduled_date: date
    completed_date: Optional[date] = None
    condition_status: Optional[str] = None
    followup_image_path: Optional[str] = None
    inspector_name: Optional[str] = None
    notes: Optional[str] = None
    is_overdue: bool = False


class ReportSummaryOut(BaseModel):
    id: int
    tracking_code: str
    reporter_name: Optional[str] = None
    image_path: str
    image_width: int
    image_height: int
    latitude: float
    longitude: float
    address: str
    traffic_level: str
    status: str
    ai_severity: str
    verified_severity: Optional[str] = None
    priority_score: float
    priority_tier: str
    next_inspection_date: Optional[date] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    verified_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    is_sample: bool = False
    detection_count: int
    damage_classes: list[str]
    days_elapsed: int


class ReportDetailOut(BaseModel):
    id: int
    tracking_code: str
    reporter_name: Optional[str] = None
    image_path: str
    image_width: int
    image_height: int
    latitude: float
    longitude: float
    address: str
    traffic_level: str
    status: str
    ai_severity: str
    verified_severity: Optional[str] = None
    priority_score: float
    priority_tier: str
    officer_notes: Optional[str] = None
    next_inspection_date: Optional[date] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    verified_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    is_sample: bool = False
    detections: list[DetectionOut]
    inspections: list[InspectionOut]
    priority_breakdown: PriorityBreakdownOut


class ReportTrackOut(BaseModel):
    tracking_code: str
    reporter_name: Optional[str] = None
    image_path: str
    image_width: int
    image_height: int
    latitude: float
    longitude: float
    address: str
    traffic_level: str
    status: str
    ai_severity: str
    verified_severity: Optional[str] = None
    priority_score: float
    priority_tier: str
    officer_notes: Optional[str] = None
    next_inspection_date: Optional[date] = None
    created_at: datetime
    updated_at: Optional[datetime] = None
    verified_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    detections: list[DetectionOut]
    inspections: list[InspectionOut]


class ReverseGeocodeResponse(BaseModel):
    latitude: float
    longitude: float
    address: str
    source: Literal["nominatim", "fallback"]


class ReportVerifyRequest(BaseModel):
    verified_severity: Optional[SeverityLevel] = None
    clear_verified_severity: bool = False
    traffic_level: Optional[TrafficLevel] = None
    status: Optional[ReportStatus] = None
    officer_notes: Optional[str] = None
    next_inspection_date: Optional[date] = None
    rejected_detection_ids: list[int] = Field(default_factory=list)
    restored_detection_ids: list[int] = Field(default_factory=list)
    deleted_detection_ids: list[int] = Field(default_factory=list)
    added_detections: list[DetectionInput] = Field(default_factory=list)


class DeleteReportResponse(BaseModel):
    deleted: bool
    id: int
