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
    report_tracking_code: Optional[str] = None
    report_address: Optional[str] = None
    report_status: Optional[str] = None
    report_priority_tier: Optional[str] = None
    report_priority_score: Optional[float] = None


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
    verified_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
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
    verified_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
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
    verified_at: Optional[datetime] = None
    resolved_at: Optional[datetime] = None
    detections: list[DetectionOut]
    inspections: list[InspectionOut]


class ReportStatsOut(BaseModel):
    total_reports: int
    active_reports: int
    critical_count: int
    pending_verification_count: int
    overdue_inspections_count: int
    by_tier: dict[str, int]
    by_damage_class: dict[str, int]
    by_status: dict[str, int]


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


class PriorityConfigOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    weight_severity: float
    weight_traffic: float
    weight_age: float
    age_cap_days: int
    updated_at: datetime


class PriorityConfigUpdate(BaseModel):
    weight_severity: float = Field(ge=0.0, le=1.0)
    weight_traffic: float = Field(ge=0.0, le=1.0)
    weight_age: float = Field(ge=0.0, le=1.0)
    age_cap_days: int = Field(default=30, ge=1, le=365)

    @model_validator(mode="after")
    def _validate_weights_sum(self) -> "PriorityConfigUpdate":
        total = self.weight_severity + self.weight_traffic + self.weight_age
        if total < 0.99 or total > 1.01:
            raise ValueError(
                f"Priority weights must sum to 1.0 (got {total:.4f})"
            )
        # Normalize minor floating-point rounding drift to exact 1.0.
        self.weight_severity = round(self.weight_severity / total, 4)
        self.weight_traffic = round(self.weight_traffic / total, 4)
        self.weight_age = round(1.0 - self.weight_severity - self.weight_traffic, 4)
        return self


class PriorityConfigUpdateResponse(BaseModel):
    config: PriorityConfigOut
    recalculated_count: int
