"""Report submission, detection preview, officer verification, and tracking routes."""

import asyncio
from datetime import date, datetime
import json
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, UploadFile
from sqlalchemy.orm import selectinload
from sqlmodel import Session, select

from app.database import get_session
from app.engine.base import DetectionItem
from app.geocoding import reverse_geocode
from app.models import Detection, Inspection, PriorityConfig, Report, utcnow
from app.schemas import (
    DeleteReportResponse,
    DetectionInput,
    DetectionOut,
    DetectPreviewResponse,
    InspectionOut,
    PriorityBreakdownOut,
    ReportDetailOut,
    ReportSummaryOut,
    ReportTrackOut,
    ReportVerifyRequest,
    ReverseGeocodeResponse,
)
from app.scoring import (
    ACTIVE_STATUSES,
    apply_priority_to_report,
    compute_priority,
)
from app.storage import read_and_validate_image, save_image_to_uploads

router = APIRouter(prefix="/api", tags=["reports"])

VALID_TRAFFIC_LEVELS = {"rendah", "sedang", "tinggi"}


def _get_priority_config(session: Session) -> PriorityConfig:
    config = session.get(PriorityConfig, 1)
    if config is None:
        config = PriorityConfig(id=1)
        session.add(config)
        session.commit()
        session.refresh(config)
    return config


def _generate_tracking_code(session: Session, year: int) -> str:
    prefix = f"JS-{year}-"
    existing = session.exec(
        select(Report.tracking_code).where(Report.tracking_code.like(f"{prefix}%"))
    ).all()
    max_seq = 0
    for code in existing:
        parts = code.split("-")
        if len(parts) == 3 and parts[2].isdigit():
            max_seq = max(max_seq, int(parts[2]))
    return f"{prefix}{max_seq + 1:04d}"


def _build_inspection_out(inspection: Inspection, today: date) -> InspectionOut:
    is_overdue = (
        inspection.completed_date is None and inspection.scheduled_date < today
    )
    return InspectionOut(
        id=inspection.id,  # type: ignore[arg-type]
        report_id=inspection.report_id,
        scheduled_date=inspection.scheduled_date,
        completed_date=inspection.completed_date,
        condition_status=inspection.condition_status,
        followup_image_path=inspection.followup_image_path,
        inspector_name=inspection.inspector_name,
        notes=inspection.notes,
        is_overdue=is_overdue,
    )


def _build_report_detail(
    report: Report, config: PriorityConfig, now: datetime | None = None
) -> ReportDetailOut:
    reference_now = now or utcnow()
    today = reference_now.date()
    breakdown = compute_priority(
        detections=report.detections,
        verified_severity=report.verified_severity,
        traffic_level=report.traffic_level,
        created_at=report.created_at,
        config=config,
        now=reference_now,
    )
    inspections_sorted = sorted(
        report.inspections, key=lambda item: (item.scheduled_date, item.id or 0), reverse=True
    )
    detections_sorted = sorted(report.detections, key=lambda item: item.id or 0)

    return ReportDetailOut(
        id=report.id,  # type: ignore[arg-type]
        tracking_code=report.tracking_code,
        reporter_name=report.reporter_name,
        image_path=report.image_path,
        image_width=report.image_width,
        image_height=report.image_height,
        latitude=report.latitude,
        longitude=report.longitude,
        address=report.address,
        traffic_level=report.traffic_level,
        status=report.status,
        ai_severity=report.ai_severity,
        verified_severity=report.verified_severity,
        priority_score=report.priority_score,
        priority_tier=report.priority_tier,
        officer_notes=report.officer_notes,
        next_inspection_date=report.next_inspection_date,
        created_at=report.created_at,
        updated_at=report.updated_at,
        verified_at=report.verified_at,
        resolved_at=report.resolved_at,
        is_sample=report.is_sample,
        detections=[DetectionOut.model_validate(d) for d in detections_sorted],
        inspections=[
            _build_inspection_out(ins, today) for ins in inspections_sorted
        ],
        priority_breakdown=PriorityBreakdownOut(
            score=breakdown.score,
            tier=breakdown.tier,
            severity_factor=breakdown.severity_factor,
            traffic_factor=breakdown.traffic_factor,
            age_factor=breakdown.age_factor,
            days_elapsed=breakdown.days_elapsed,
            ai_severity=breakdown.ai_severity,
            effective_severity=breakdown.effective_severity,
        ),
    )


def _load_report_or_404(session: Session, report_id: int) -> Report:
    stmt = (
        select(Report)
        .where(Report.id == report_id)
        .options(selectinload(Report.detections), selectinload(Report.inspections))
    )
    report = session.exec(stmt).first()
    if report is None:
        raise HTTPException(status_code=404, detail="Laporan tidak ditemukan.")
    return report


@router.get("/geocode/reverse", response_model=ReverseGeocodeResponse)
async def geocode_reverse(
    lat: float = Query(..., ge=-90.0, le=90.0),
    lng: float = Query(..., ge=-180.0, le=180.0),
) -> ReverseGeocodeResponse:
    """Resolve map coordinates to an editable road address with offline fallback."""
    address, source = await asyncio.to_thread(reverse_geocode, lat, lng)
    return ReverseGeocodeResponse(
        latitude=lat,
        longitude=lng,
        address=address,
        source=source,
    )


@router.post("/detect-preview", response_model=DetectPreviewResponse)
async def detect_preview(
    request: Request,
    image: UploadFile = File(...),
    traffic_level: str = Form("sedang"),
    session: Session = Depends(get_session),
) -> DetectPreviewResponse:
    """Run AI road damage detection on an uploaded photo without saving to database."""
    if traffic_level not in VALID_TRAFFIC_LEVELS:
        raise HTTPException(
            status_code=422,
            detail="traffic_level harus salah satu dari: rendah, sedang, tinggi.",
        )

    settings = request.app.state.settings
    detector = request.app.state.detector
    pil_image, raw_bytes = await read_and_validate_image(
        image, max_upload_mb=settings.max_upload_mb
    )
    result = detector.detect(pil_image, image_bytes=raw_bytes)

    config = _get_priority_config(session)
    breakdown = compute_priority(
        detections=result.detections,
        verified_severity=None,
        traffic_level=traffic_level,
        created_at=utcnow(),
        config=config,
    )

    return DetectPreviewResponse(
        engine=result.engine,
        inference_ms=result.inference_ms,
        image_width=result.image_width,
        image_height=result.image_height,
        detections=[
            DetectionInput(
                damage_class=item.damage_class,
                confidence=item.confidence,
                x1=item.x1,
                y1=item.y1,
                x2=item.x2,
                y2=item.y2,
            )
            for item in result.detections
        ],
        suggested_severity=result.suggested_severity,
        preview_priority_score=breakdown.score,
        preview_priority_tier=breakdown.tier,
        severity_factor=breakdown.severity_factor,
        weight_severity=float(config.weight_severity),
        weight_traffic=float(config.weight_traffic),
    )


@router.post("/reports", response_model=ReportDetailOut, status_code=201)
async def create_report(
    request: Request,
    image: UploadFile = File(...),
    latitude: float = Form(...),
    longitude: float = Form(...),
    address: str = Form(...),
    traffic_level: str = Form("sedang"),
    reporter_name: Optional[str] = Form(None),
    detections_json: Optional[str] = Form(None),
    session: Session = Depends(get_session),
) -> ReportDetailOut:
    """Submit a new citizen road damage report with AI detections and priority score."""
    if traffic_level not in VALID_TRAFFIC_LEVELS:
        raise HTTPException(
            status_code=422,
            detail="traffic_level harus salah satu dari: rendah, sedang, tinggi.",
        )
    cleaned_address = address.strip()
    if not cleaned_address:
        raise HTTPException(status_code=422, detail="Alamat lokasi wajib diisi.")
    if not (-90.0 <= latitude <= 90.0) or not (-180.0 <= longitude <= 180.0):
        raise HTTPException(status_code=422, detail="Koordinat GPS tidak valid.")

    settings = request.app.state.settings
    detector = request.app.state.detector
    pil_image, raw_bytes = await read_and_validate_image(
        image, max_upload_mb=settings.max_upload_mb
    )

    parsed_detections: list[DetectionInput] = []
    if detections_json is not None and detections_json.strip():
        try:
            raw_list = json.loads(detections_json)
            if not isinstance(raw_list, list):
                raise ValueError("detections_json harus berupa array JSON.")
            parsed_detections = [DetectionInput.model_validate(item) for item in raw_list]
        except Exception as exc:
            raise HTTPException(
                status_code=422,
                detail=f"Format detections_json tidak valid: {exc}",
            ) from exc
    else:
        det_result = detector.detect(pil_image, image_bytes=raw_bytes)
        parsed_detections = [
            DetectionInput(
                damage_class=item.damage_class,
                confidence=item.confidence,
                x1=item.x1,
                y1=item.y1,
                x2=item.x2,
                y2=item.y2,
            )
            for item in det_result.detections
        ]

    rel_path, width, height = save_image_to_uploads(
        pil_image, settings.uploads_dir, "reports"
    )
    now = utcnow()
    tracking_code = _generate_tracking_code(session, now.year)
    cleaned_reporter = reporter_name.strip() if reporter_name else None

    report = Report(
        tracking_code=tracking_code,
        reporter_name=cleaned_reporter or None,
        image_path=rel_path,
        image_width=width,
        image_height=height,
        latitude=latitude,
        longitude=longitude,
        address=cleaned_address,
        traffic_level=traffic_level,
        status="pending_verification",
        created_at=now,
        is_sample=False,
    )
    session.add(report)
    session.flush()

    detection_rows: list[Detection] = []
    for item in parsed_detections:
        det_row = Detection(
            report_id=report.id,  # type: ignore[arg-type]
            source="ai",
            damage_class=item.damage_class,
            confidence=item.confidence,
            x1=item.x1,
            y1=item.y1,
            x2=item.x2,
            y2=item.y2,
            status="active",
        )
        session.add(det_row)
        detection_rows.append(det_row)

    config = _get_priority_config(session)
    apply_priority_to_report(report, detection_rows, config, now=now, force=True)
    session.commit()

    loaded = _load_report_or_404(session, report.id)  # type: ignore[arg-type]
    return _build_report_detail(loaded, config, now=now)


@router.get("/reports/track/{code}", response_model=ReportTrackOut)
def track_report(
    code: str, session: Session = Depends(get_session)
) -> ReportTrackOut:
    """Public lookup by case-insensitive tracking code."""
    normalized_code = code.strip().upper()
    stmt = (
        select(Report)
        .where(Report.tracking_code == normalized_code)
        .options(selectinload(Report.detections), selectinload(Report.inspections))
    )
    report = session.exec(stmt).first()
    if report is None:
        raise HTTPException(
            status_code=404,
            detail=f"Laporan dengan kode '{normalized_code}' tidak ditemukan.",
        )

    today = utcnow().date()
    active_detections = [
        DetectionOut.model_validate(d)
        for d in sorted(report.detections, key=lambda x: x.id or 0)
        if d.status == "active"
    ]
    inspections_sorted = sorted(
        report.inspections, key=lambda item: (item.scheduled_date, item.id or 0), reverse=True
    )

    return ReportTrackOut(
        tracking_code=report.tracking_code,
        reporter_name=report.reporter_name,
        image_path=report.image_path,
        image_width=report.image_width,
        image_height=report.image_height,
        latitude=report.latitude,
        longitude=report.longitude,
        address=report.address,
        traffic_level=report.traffic_level,
        status=report.status,
        ai_severity=report.ai_severity,
        verified_severity=report.verified_severity,
        priority_score=report.priority_score,
        priority_tier=report.priority_tier,
        officer_notes=report.officer_notes,
        next_inspection_date=report.next_inspection_date,
        created_at=report.created_at,
        updated_at=report.updated_at,
        verified_at=report.verified_at,
        resolved_at=report.resolved_at,
        detections=active_detections,
        inspections=[
            _build_inspection_out(ins, today) for ins in inspections_sorted
        ],
    )


@router.get("/reports", response_model=list[ReportSummaryOut])
def list_reports(
    status: Optional[str] = Query(default=None),
    damage_class: Optional[str] = Query(default=None),
    traffic_level: Optional[str] = Query(default=None),
    priority_tier: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    sort_by: Literal["priority_score", "created_at"] = Query(default="priority_score"),
    order: Literal["asc", "desc"] = Query(default="desc"),
    session: Session = Depends(get_session),
) -> list[ReportSummaryOut]:
    """List and filter reports with fresh active priority scores."""
    now = utcnow()
    config = _get_priority_config(session)
    reports = session.exec(
        select(Report).options(selectinload(Report.detections))
    ).all()

    dirty = False
    for report in reports:
        if report.status in ACTIVE_STATUSES:
            prev_score, prev_tier = report.priority_score, report.priority_tier
            apply_priority_to_report(report, report.detections, config, now=now)
            if report.priority_score != prev_score or report.priority_tier != prev_tier:
                dirty = True
    if dirty:
        session.commit()

    allowed_statuses: set[str] | None = None
    if status:
        if status == "active":
            allowed_statuses = set(ACTIVE_STATUSES)
        else:
            allowed_statuses = {s.strip() for s in status.split(",") if s.strip()}

    allowed_classes: set[str] | None = None
    if damage_class:
        allowed_classes = {c.strip().upper() for c in damage_class.split(",") if c.strip()}

    allowed_tiers: set[str] | None = None
    if priority_tier:
        allowed_tiers = {t.strip().lower() for t in priority_tier.split(",") if t.strip()}

    search_term = search.strip().lower() if search and search.strip() else None

    filtered: list[Report] = []
    for report in reports:
        if allowed_statuses is not None and report.status not in allowed_statuses:
            continue
        if traffic_level and report.traffic_level != traffic_level:
            continue
        if allowed_tiers is not None and report.priority_tier not in allowed_tiers:
            continue
        active_classes = {
            d.damage_class for d in report.detections if d.status == "active"
        }
        if allowed_classes is not None and not (active_classes & allowed_classes):
            continue
        if search_term is not None:
            haystack = f"{report.tracking_code} {report.address}".lower()
            if search_term not in haystack:
                continue
        filtered.append(report)

    reverse = order == "desc"
    if sort_by == "created_at":
        filtered.sort(key=lambda r: (r.created_at, r.id or 0), reverse=reverse)
    else:
        filtered.sort(
            key=lambda r: (r.priority_score, r.created_at, r.id or 0), reverse=reverse
        )

    summaries: list[ReportSummaryOut] = []
    for report in filtered:
        active_dets = [d for d in report.detections if d.status == "active"]
        seen_classes: list[str] = []
        for d in active_dets:
            if d.damage_class not in seen_classes:
                seen_classes.append(d.damage_class)
        now_naive = now.replace(tzinfo=None) if now.tzinfo else now
        created_naive = (
            report.created_at.replace(tzinfo=None)
            if report.created_at.tzinfo
            else report.created_at
        )
        days_elapsed = max(0, (now_naive - created_naive).days)

        summaries.append(
            ReportSummaryOut(
                id=report.id,  # type: ignore[arg-type]
                tracking_code=report.tracking_code,
                reporter_name=report.reporter_name,
                image_path=report.image_path,
                image_width=report.image_width,
                image_height=report.image_height,
                latitude=report.latitude,
                longitude=report.longitude,
                address=report.address,
                traffic_level=report.traffic_level,
                status=report.status,
                ai_severity=report.ai_severity,
                verified_severity=report.verified_severity,
                priority_score=report.priority_score,
                priority_tier=report.priority_tier,
                next_inspection_date=report.next_inspection_date,
                created_at=report.created_at,
                updated_at=report.updated_at,
                verified_at=report.verified_at,
                resolved_at=report.resolved_at,
                is_sample=report.is_sample,
                detection_count=len(active_dets),
                damage_classes=seen_classes,
                days_elapsed=days_elapsed,
            )
        )
    return summaries


@router.get("/reports/{report_id}", response_model=ReportDetailOut)
def get_report_detail(
    report_id: int, session: Session = Depends(get_session)
) -> ReportDetailOut:
    """Get full report details, detections, inspections, and priority breakdown."""
    now = utcnow()
    config = _get_priority_config(session)
    report = _load_report_or_404(session, report_id)
    if report.is_sample:
        raise HTTPException(
            status_code=403,
            detail="Laporan contoh ini terkunci dan tidak dapat dibuka.",
        )
    if report.status in ACTIVE_STATUSES:
        apply_priority_to_report(report, report.detections, config, now=now)
        session.commit()
    return _build_report_detail(report, config, now=now)


@router.patch("/reports/{report_id}/verify", response_model=ReportDetailOut)
def verify_report(
    report_id: int,
    payload: ReportVerifyRequest,
    session: Session = Depends(get_session),
) -> ReportDetailOut:
    """Officer Human-in-the-Loop verification, bounding-box editing, and status update."""
    now = utcnow()
    report = _load_report_or_404(session, report_id)
    if report.is_sample:
        raise HTTPException(
            status_code=403,
            detail="Laporan contoh ini terkunci dan tidak dapat diubah.",
        )
    det_by_id = {d.id: d for d in report.detections if d.id is not None}

    for det_id in payload.rejected_detection_ids:
        if det_id in det_by_id:
            det_by_id[det_id].status = "rejected"

    for det_id in payload.restored_detection_ids:
        if det_id in det_by_id:
            det_by_id[det_id].status = "active"

    for det_id in payload.deleted_detection_ids:
        det = det_by_id.get(det_id)
        if det is not None:
            session.delete(det)
            report.detections.remove(det)

    for item in payload.added_detections:
        new_det = Detection(
            report_id=report.id,  # type: ignore[arg-type]
            source="officer",
            damage_class=item.damage_class,
            confidence=item.confidence if item.confidence is not None else 1.0,
            x1=item.x1,
            y1=item.y1,
            x2=item.x2,
            y2=item.y2,
            status="active",
        )
        session.add(new_det)
        report.detections.append(new_det)

    if payload.clear_verified_severity:
        report.verified_severity = None
    elif payload.verified_severity is not None:
        report.verified_severity = payload.verified_severity

    if payload.traffic_level is not None:
        report.traffic_level = payload.traffic_level

    if payload.officer_notes is not None:
        report.officer_notes = payload.officer_notes.strip() or None

    if payload.next_inspection_date is not None:
        report.next_inspection_date = payload.next_inspection_date
        open_inspection = next(
            (ins for ins in report.inspections if ins.completed_date is None),
            None,
        )
        if open_inspection is not None:
            open_inspection.scheduled_date = payload.next_inspection_date
        else:
            ins = Inspection(
                report_id=report.id,  # type: ignore[arg-type]
                scheduled_date=payload.next_inspection_date,
            )
            session.add(ins)
            report.inspections.append(ins)

    if payload.status is not None:
        report.status = payload.status
        if payload.status in {"verified", "scheduled", "in_progress"} and report.verified_at is None:
            report.verified_at = now
        if payload.status == "resolved":
            if report.verified_at is None:
                report.verified_at = now
            if report.resolved_at is None:
                report.resolved_at = now
        elif payload.status in ACTIVE_STATUSES:
            report.resolved_at = None

    report.updated_at = now
    config = _get_priority_config(session)
    apply_priority_to_report(report, report.detections, config, now=now)
    session.commit()

    refreshed = _load_report_or_404(session, report_id)
    return _build_report_detail(refreshed, config, now=now)


@router.delete("/reports/{report_id}", response_model=DeleteReportResponse)
def delete_report(
    report_id: int,
    request: Request,
    session: Session = Depends(get_session),
) -> DeleteReportResponse:
    """Permanently delete a non-sample report, its child records, and uploaded files."""
    report = _load_report_or_404(session, report_id)
    if report.is_sample:
        raise HTTPException(
            status_code=403,
            detail="Laporan contoh tidak dapat dihapus.",
        )

    rel_paths = [report.image_path] + [
        ins.followup_image_path
        for ins in report.inspections
        if ins.followup_image_path
    ]

    session.delete(report)
    session.commit()

    uploads_root = request.app.state.settings.uploads_dir.resolve()
    for rel_path in rel_paths:
        cleaned = (rel_path or "").replace("\\", "/").lstrip("/")
        if not cleaned or cleaned.startswith("samples/"):
            continue
        candidate = (uploads_root / cleaned).resolve()
        if candidate.is_relative_to(uploads_root):
            try:
                candidate.unlink(missing_ok=True)
            except OSError:
                pass

    return DeleteReportResponse(deleted=True, id=report_id)
