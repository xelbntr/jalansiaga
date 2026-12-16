"""Priority weight calibration routes."""

from fastapi import APIRouter, Depends
from sqlalchemy.orm import selectinload
from sqlmodel import Session, select

from app.database import get_session
from app.models import PriorityConfig, Report, utcnow
from app.schemas import (
    PriorityConfigOut,
    PriorityConfigUpdate,
    PriorityConfigUpdateResponse,
)
from app.scoring import ACTIVE_STATUSES, apply_priority_to_report

router = APIRouter(prefix="/api", tags=["settings"])


def _get_or_create_config(session: Session) -> PriorityConfig:
    config = session.get(PriorityConfig, 1)
    if config is None:
        config = PriorityConfig(id=1)
        session.add(config)
        session.commit()
        session.refresh(config)
    return config


@router.get("/settings/priority", response_model=PriorityConfigOut)
def get_priority_settings(
    session: Session = Depends(get_session),
) -> PriorityConfigOut:
    """Return current priority formula weights and age cap."""
    config = _get_or_create_config(session)
    return PriorityConfigOut.model_validate(config)


@router.put("/settings/priority", response_model=PriorityConfigUpdateResponse)
def update_priority_settings(
    payload: PriorityConfigUpdate,
    session: Session = Depends(get_session),
) -> PriorityConfigUpdateResponse:
    """Persist new priority weights and recalculate all active report priorities."""
    now = utcnow()
    config = _get_or_create_config(session)
    config.weight_severity = payload.weight_severity
    config.weight_traffic = payload.weight_traffic
    config.weight_age = payload.weight_age
    config.age_cap_days = payload.age_cap_days
    config.updated_at = now

    active_reports = session.exec(
        select(Report)
        .where(Report.status.in_(ACTIVE_STATUSES))
        .options(selectinload(Report.detections))
    ).all()

    for report in active_reports:
        apply_priority_to_report(report, report.detections, config, now=now)

    session.commit()
    session.refresh(config)

    return PriorityConfigUpdateResponse(
        config=PriorityConfigOut.model_validate(config),
        recalculated_count=len(active_reports),
    )
