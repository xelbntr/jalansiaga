"""Re-inspection scheduling and follow-up logging routes."""

from datetime import date
from typing import Literal, Optional

from fastapi import APIRouter, Depends, File, Form, HTTPException, Query, Request, Response, UploadFile
from sqlmodel import Session, select

from app.database import get_session
from app.models import Inspection, Report, utcnow
from app.schemas import InspectionOut
from app.storage import read_and_validate_image, save_image_to_uploads

router = APIRouter(prefix="/api", tags=["inspections"])

VALID_CONDITIONS = {"membaik", "stabil", "memburuk"}


def _sync_report_next_inspection(session: Session, report: Report) -> None:
    open_dates = [
        ins.scheduled_date
        for ins in session.exec(
            select(Inspection).where(
                Inspection.report_id == report.id,
                Inspection.completed_date.is_(None),
            )
        ).all()
    ]
    report.next_inspection_date = min(open_dates) if open_dates else None


@router.post("/reports/{report_id}/inspections", response_model=InspectionOut)
async def upsert_report_inspection(
    report_id: int,
    request: Request,
    response: Response,
    inspection_id: Optional[int] = Form(None),
    scheduled_date: Optional[date] = Form(None),
    completed_date: Optional[date] = Form(None),
    condition_status: Optional[str] = Form(None),
    inspector_name: Optional[str] = Form(None),
    notes: Optional[str] = Form(None),
    followup_image: Optional[UploadFile] = File(None),
    session: Session = Depends(get_session),
) -> InspectionOut:
    """Schedule a new re-inspection or complete an existing one with optional follow-up photo."""
    report = session.get(Report, report_id)
    if report is None:
        raise HTTPException(status_code=404, detail="Laporan tidak ditemukan.")

    if condition_status is not None and condition_status != "":
        if condition_status not in VALID_CONDITIONS:
            raise HTTPException(
                status_code=422,
                detail="condition_status harus salah satu dari: membaik, stabil, memburuk.",
            )
    else:
        condition_status = None

    settings = request.app.state.settings
    followup_path: Optional[str] = None
    if followup_image is not None and followup_image.filename:
        pil_image, _ = await read_and_validate_image(
            followup_image, max_upload_mb=settings.max_upload_mb
        )
        followup_path, _, _ = save_image_to_uploads(
            pil_image, settings.uploads_dir, "inspections"
        )

    today = utcnow().date()
    if inspection_id is not None:
        inspection = session.get(Inspection, inspection_id)
        if inspection is None or inspection.report_id != report_id:
            raise HTTPException(status_code=404, detail="Jadwal inspeksi tidak ditemukan.")
        if scheduled_date is not None:
            inspection.scheduled_date = scheduled_date
        if completed_date is not None:
            inspection.completed_date = completed_date
        elif condition_status is not None and inspection.completed_date is None:
            inspection.completed_date = today
        if condition_status is not None:
            inspection.condition_status = condition_status
        if inspector_name is not None:
            inspection.inspector_name = inspector_name.strip() or None
        if notes is not None:
            inspection.notes = notes.strip() or None
        if followup_path is not None:
            inspection.followup_image_path = followup_path
        response.status_code = 200
    else:
        if scheduled_date is None:
            raise HTTPException(
                status_code=422,
                detail="scheduled_date wajib diisi untuk membuat jadwal inspeksi baru.",
            )
        effective_completed = completed_date
        if effective_completed is None and condition_status is not None:
            effective_completed = today
        inspection = Inspection(
            report_id=report_id,
            scheduled_date=scheduled_date,
            completed_date=effective_completed,
            condition_status=condition_status,
            followup_image_path=followup_path,
            inspector_name=inspector_name.strip() if inspector_name else None,
            notes=notes.strip() if notes else None,
        )
        session.add(inspection)
        session.flush()
        response.status_code = 201

    if inspection.completed_date is None and report.status == "verified":
        report.status = "scheduled"

    _sync_report_next_inspection(session, report)
    session.commit()
    session.refresh(inspection)
    session.refresh(report)

    is_overdue = inspection.completed_date is None and inspection.scheduled_date < today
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
        report_tracking_code=report.tracking_code,
        report_address=report.address,
        report_status=report.status,
        report_priority_tier=report.priority_tier,
        report_priority_score=report.priority_score,
    )


@router.get("/inspections", response_model=list[InspectionOut])
def list_inspections(
    filter: Literal["all", "upcoming", "overdue", "completed"] = Query(default="all"),
    session: Session = Depends(get_session),
) -> list[InspectionOut]:
    """List upcoming, overdue, or completed re-inspections enriched with report context."""
    today = utcnow().date()
    rows = session.exec(
        select(Inspection, Report).join(Report, Inspection.report_id == Report.id)
    ).all()

    results: list[InspectionOut] = []
    for inspection, report in rows:
        is_completed = inspection.completed_date is not None
        is_overdue = (not is_completed) and (inspection.scheduled_date < today)
        is_upcoming = (not is_completed) and (inspection.scheduled_date >= today)

        if filter == "overdue" and not is_overdue:
            continue
        if filter == "upcoming" and not is_upcoming:
            continue
        if filter == "completed" and not is_completed:
            continue

        results.append(
            InspectionOut(
                id=inspection.id,  # type: ignore[arg-type]
                report_id=inspection.report_id,
                scheduled_date=inspection.scheduled_date,
                completed_date=inspection.completed_date,
                condition_status=inspection.condition_status,
                followup_image_path=inspection.followup_image_path,
                inspector_name=inspection.inspector_name,
                notes=inspection.notes,
                is_overdue=is_overdue,
                report_tracking_code=report.tracking_code,
                report_address=report.address,
                report_status=report.status,
                report_priority_tier=report.priority_tier,
                report_priority_score=report.priority_score,
            )
        )

    # Show open overdue/upcoming inspections sorted earliest first, then completed newest first.
    results.sort(
        key=lambda item: (
            item.completed_date is not None,
            item.scheduled_date if item.completed_date is None else date.min,
            -(item.id),
        )
    )
    return results
