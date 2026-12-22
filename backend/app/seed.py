"""Idempotent Indonesian sample dataset seeder with procedurally rendered road images."""

from datetime import timedelta
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw
from sqlmodel import Session, select

from app.config import Settings
from app.database import create_db_engine, init_db
from app.models import Detection, Inspection, PriorityConfig, Report, utcnow
from app.scoring import apply_priority_to_report


def _draw_road_scene(
    output_path: Path,
    detections: list[dict[str, Any]],
    repaired: bool = False,
) -> tuple[int, int]:
    """Generate a realistic 800x600 synthetic asphalt road photo with damage features."""
    width, height = 800, 600
    img = Image.new("RGB", (width, height), (72, 76, 82))
    draw = ImageDraw.Draw(img)

    # Subtle sky/roadside top strip and asphalt surface
    draw.rectangle((0, 0, width, 120), fill=(166, 192, 212))
    draw.rectangle((0, 120, width, 155), fill=(86, 118, 72))
    draw.rectangle((0, 155, width, height), fill=(68, 72, 78))

    # Shoulder edge lines & dashed center lane markings
    draw.line((55, 165, 15, height), fill=(224, 224, 224), width=5)
    draw.line((width - 55, 165, width - 15, height), fill=(224, 224, 224), width=5)
    for y in range(185, height, 75):
        draw.rectangle((width // 2 - 6, y, width // 2 + 6, min(height, y + 38)), fill=(235, 198, 65))

    # Asphalt texture speckles
    for row in range(170, height, 18):
        for col in range(30, width - 30, 29):
            shade = 60 + ((row * 13 + col * 7) % 20)
            draw.point((col, row), fill=(shade, shade + 2, shade + 4))

    if repaired:
        # Fresh dark asphalt patch representing repaired road surface
        draw.rounded_rectangle((220, 290, 580, 490), radius=18, fill=(44, 47, 52), outline=(88, 92, 98), width=3)
    else:
        for det in detections:
            x1 = int(det["x1"] * width)
            y1 = int(det["y1"] * height)
            x2 = int(det["x2"] * width)
            y2 = int(det["y2"] * height)
            cx = (x1 + x2) // 2
            cy = (y1 + y2) // 2
            cls = det["damage_class"]

            if cls == "D40":
                # Pothole: dark irregular cavity with gravel rim
                draw.ellipse((x1, y1, x2, y2), fill=(36, 34, 32), outline=(112, 104, 96), width=4)
                inset_x = max(4, (x2 - x1) // 6)
                inset_y = max(4, (y2 - y1) // 6)
                draw.ellipse((x1 + inset_x, y1 + inset_y, x2 - inset_x, y2 - inset_y), fill=(24, 22, 20))
            elif cls == "D20":
                # Alligator crack: interconnected polygonal cracks
                draw.rectangle((x1, y1, x2, y2), fill=(58, 61, 66))
                step_x = max(18, (x2 - x1) // 4)
                step_y = max(18, (y2 - y1) // 3)
                for gx in range(x1, x2, step_x):
                    draw.line((gx, y1, min(x2, gx + step_x // 2), y2), fill=(26, 28, 30), width=3)
                for gy in range(y1, y2, step_y):
                    draw.line((x1, gy, x2, min(y2, gy + step_y // 3)), fill=(26, 28, 30), width=3)
            elif cls == "D10":
                # Transverse crack: jagged horizontal crack
                pts = [
                    (x1, cy - 4),
                    (x1 + (x2 - x1) // 3, cy + 6),
                    (x1 + 2 * (x2 - x1) // 3, cy - 5),
                    (x2, cy + 3),
                ]
                draw.line(pts, fill=(24, 25, 28), width=5)
            else:
                # D00 Longitudinal crack: jagged vertical crack
                pts = [
                    (cx - 5, y1),
                    (cx + 6, y1 + (y2 - y1) // 3),
                    (cx - 4, y1 + 2 * (y2 - y1) // 3),
                    (cx + 4, y2),
                ]
                draw.line(pts, fill=(24, 25, 28), width=5)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    img.save(output_path, format="JPEG", quality=88, optimize=True)
    return width, height


def seed_sample_data(
    session: Session, uploads_dir: Path, force: bool = False
) -> int:
    """Populate realistic Indonesian road damage sample reports and inspections if empty."""
    existing_report = session.exec(select(Report.id)).first()
    if existing_report is not None and not force:
        return 0

    now = utcnow()
    today = now.date()
    year = now.year

    config = session.get(PriorityConfig, 1)
    if config is None:
        config = PriorityConfig(id=1)
        session.add(config)
        session.flush()

    samples: list[dict[str, Any]] = [
        {
            "tracking_code": f"JS-{year}-0001",
            "reporter_name": "Budi Santoso",
            "filename": "sample_d40_sudirman.jpg",
            "latitude": -6.2246,
            "longitude": 106.8087,
            "address": "Jl. Jenderal Sudirman Km 4, Jakarta Selatan",
            "traffic_level": "tinggi",
            "status": "pending_verification",
            "verified_severity": None,
            "officer_notes": None,
            "days_ago": 24,
            "verified_days_ago": None,
            "resolved_days_ago": None,
            "detections": [
                {"damage_class": "D40", "confidence": 0.93, "x1": 0.24, "y1": 0.54, "x2": 0.56, "y2": 0.78},
                {"damage_class": "D20", "confidence": 0.84, "x1": 0.58, "y1": 0.58, "x2": 0.86, "y2": 0.82},
            ],
        },
        {
            "tracking_code": f"JS-{year}-0002",
            "reporter_name": "Siti Rahmawati",
            "filename": "sample_d40_d20_bsd.jpg",
            "latitude": -6.3016,
            "longitude": 106.6524,
            "address": "Jl. Raya Serpong - BSD Sektor VII, Tangerang Selatan",
            "traffic_level": "tinggi",
            "status": "verified",
            "verified_severity": "berat",
            "officer_notes": "Lubang dalam di lajur kiri dekat putaran balik, berisiko bagi pengendara motor.",
            "days_ago": 15,
            "verified_days_ago": 11,
            "resolved_days_ago": None,
            "detections": [
                {"damage_class": "D40", "confidence": 0.91, "x1": 0.32, "y1": 0.48, "x2": 0.66, "y2": 0.74},
            ],
        },
        {
            "tracking_code": f"JS-{year}-0003",
            "reporter_name": "Andi Wijaya",
            "filename": "sample_d20_margonda.jpg",
            "latitude": -6.3728,
            "longitude": 106.8322,
            "address": "Jl. Margonda Raya No. 218, Depok",
            "traffic_level": "tinggi",
            "status": "scheduled",
            "verified_severity": "sedang",
            "officer_notes": "Retak kulit buaya sepanjang 6 meter menjelang halte, dijadwalkan penambalan.",
            "days_ago": 18,
            "verified_days_ago": 12,
            "resolved_days_ago": None,
            "detections": [
                {"damage_class": "D20", "confidence": 0.88, "x1": 0.18, "y1": 0.46, "x2": 0.74, "y2": 0.76},
            ],
            "inspection": {
                "scheduled_offset_days": -3,  # Overdue inspection
                "completed_offset_days": None,
                "condition_status": None,
                "inspector_name": "Petugas Hendra",
                "notes": "Inspeksi pra-perbaikan untuk pengukuran volume aspal.",
            },
        },
        {
            "tracking_code": f"JS-{year}-0004",
            "reporter_name": "Dewi Lestari",
            "filename": "sample_d40_antapani.jpg",
            "latitude": -6.9175,
            "longitude": 107.6596,
            "address": "Jl. Terusan Jakarta, Antapani, Bandung",
            "traffic_level": "sedang",
            "status": "in_progress",
            "verified_severity": "berat",
            "officer_notes": "Tim lapangan sedang melakukan pemadatan pondasi agregat sebelum pengaspalan ulang.",
            "days_ago": 31,
            "verified_days_ago": 20,
            "resolved_days_ago": None,
            "detections": [
                {"damage_class": "D40", "confidence": 0.89, "x1": 0.28, "y1": 0.52, "x2": 0.54, "y2": 0.72},
                {"damage_class": "D10", "confidence": 0.79, "x1": 0.16, "y1": 0.38, "x2": 0.78, "y2": 0.49},
            ],
            "inspection": {
                "scheduled_offset_days": 2,
                "completed_offset_days": None,
                "condition_status": None,
                "inspector_name": "Petugas Rina",
                "notes": "Cek kerataan permukaan pasca-pemadatan.",
            },
        },
        {
            "tracking_code": f"JS-{year}-0005",
            "reporter_name": "Rizky Pratama",
            "filename": "sample_d10_bintaro.jpg",
            "latitude": -6.2768,
            "longitude": 106.7244,
            "address": "Jl. Boulevard Bintaro Jaya Sektor 9, Tangerang Selatan",
            "traffic_level": "sedang",
            "status": "pending_verification",
            "verified_severity": None,
            "officer_notes": None,
            "days_ago": 6,
            "verified_days_ago": None,
            "resolved_days_ago": None,
            "detections": [
                {"damage_class": "D10", "confidence": 0.82, "x1": 0.16, "y1": 0.52, "x2": 0.82, "y2": 0.64},
            ],
        },
        {
            "tracking_code": f"JS-{year}-0006",
            "reporter_name": "Ahmad Fauzi",
            "filename": "sample_d00_kemang.jpg",
            "latitude": -6.2608,
            "longitude": 106.8142,
            "address": "Jl. Kemang Selatan Raya No. 45, Jakarta Selatan",
            "traffic_level": "rendah",
            "status": "pending_verification",
            "verified_severity": None,
            "officer_notes": None,
            "days_ago": 2,
            "verified_days_ago": None,
            "resolved_days_ago": None,
            "detections": [
                {"damage_class": "D00", "confidence": 0.81, "x1": 0.42, "y1": 0.34, "x2": 0.56, "y2": 0.82},
            ],
        },
        {
            "tracking_code": f"JS-{year}-0007",
            "reporter_name": "Nadia Putri",
            "filename": "sample_d20_pasteur.jpg",
            "latitude": -6.8946,
            "longitude": 107.5861,
            "address": "Jl. Dr. Djunjunan (Pasteur) Km 2, Bandung",
            "traffic_level": "tinggi",
            "status": "scheduled",
            "verified_severity": "sedang",
            "officer_notes": "Retak memanjang dan kulit buaya di lajur lambat arah gerbang tol.",
            "days_ago": 9,
            "verified_days_ago": 5,
            "resolved_days_ago": None,
            "detections": [
                {"damage_class": "D20", "confidence": 0.86, "x1": 0.22, "y1": 0.48, "x2": 0.62, "y2": 0.74},
                {"damage_class": "D00", "confidence": 0.77, "x1": 0.64, "y1": 0.36, "x2": 0.76, "y2": 0.78},
            ],
            "inspection": {
                "scheduled_offset_days": 5,
                "completed_offset_days": None,
                "condition_status": None,
                "inspector_name": "Petugas Dimas",
                "notes": "Evaluasi pelebaran retakan akibat beban truk.",
            },
        },
        {
            "tracking_code": f"JS-{year}-0008",
            "reporter_name": "Hendra Gunawan",
            "filename": "sample_resolved_bekasi.jpg",
            "latitude": -6.2415,
            "longitude": 106.9924,
            "address": "Jl. Ahmad Yani No. 12, Bekasi Selatan",
            "traffic_level": "sedang",
            "status": "resolved",
            "verified_severity": "sedang",
            "officer_notes": "Penambalan hotmix telah selesai dan permukaan jalan kembali rata.",
            "days_ago": 21,
            "verified_days_ago": 18,
            "resolved_days_ago": 4,
            "detections": [
                {"damage_class": "D10", "confidence": 0.85, "x1": 0.20, "y1": 0.50, "x2": 0.76, "y2": 0.62},
            ],
            "inspection": {
                "scheduled_offset_days": -5,
                "completed_offset_days": -4,
                "condition_status": "membaik",
                "inspector_name": "Petugas Hendra",
                "notes": "Lapisan tambalan padat, tidak ada genangan air.",
                "followup_filename": "sample_resolved_bekasi_followup.jpg",
            },
        },
    ]

    created_count = 0
    for item in samples:
        rel_path = f"samples/{item['filename']}"
        width, height = _draw_road_scene(
            uploads_dir / rel_path,
            detections=item["detections"],
            repaired=False,
        )

        created_at = now - timedelta(days=item["days_ago"])
        verified_at = (
            now - timedelta(days=item["verified_days_ago"])
            if item["verified_days_ago"] is not None
            else None
        )
        resolved_at = (
            now - timedelta(days=item["resolved_days_ago"])
            if item["resolved_days_ago"] is not None
            else None
        )

        ins_data = item.get("inspection")
        next_inspection_date = None
        if ins_data and ins_data["completed_offset_days"] is None:
            next_inspection_date = today + timedelta(days=ins_data["scheduled_offset_days"])

        report = Report(
            tracking_code=item["tracking_code"],
            reporter_name=item["reporter_name"],
            image_path=rel_path,
            image_width=width,
            image_height=height,
            latitude=item["latitude"],
            longitude=item["longitude"],
            address=item["address"],
            traffic_level=item["traffic_level"],
            status=item["status"],
            verified_severity=item["verified_severity"],
            officer_notes=item["officer_notes"],
            next_inspection_date=next_inspection_date,
            created_at=created_at,
            updated_at=resolved_at or verified_at,
            verified_at=verified_at,
            resolved_at=resolved_at,
            is_sample=True,
        )
        session.add(report)
        session.flush()

        det_rows: list[Detection] = []
        for det in item["detections"]:
            row = Detection(
                report_id=report.id,  # type: ignore[arg-type]
                source="ai",
                damage_class=det["damage_class"],
                confidence=det["confidence"],
                x1=det["x1"],
                y1=det["y1"],
                x2=det["x2"],
                y2=det["y2"],
                status="active",
            )
            session.add(row)
            det_rows.append(row)

        apply_priority_to_report(report, det_rows, config, now=now, force=True)

        if ins_data:
            followup_rel: str | None = None
            if ins_data.get("followup_filename"):
                followup_rel = f"samples/{ins_data['followup_filename']}"
                _draw_road_scene(
                    uploads_dir / followup_rel,
                    detections=[],
                    repaired=True,
                )

            completed_date = (
                today + timedelta(days=ins_data["completed_offset_days"])
                if ins_data["completed_offset_days"] is not None
                else None
            )
            session.add(
                Inspection(
                    report_id=report.id,  # type: ignore[arg-type]
                    scheduled_date=today + timedelta(days=ins_data["scheduled_offset_days"]),
                    completed_date=completed_date,
                    condition_status=ins_data["condition_status"],
                    followup_image_path=followup_rel,
                    inspector_name=ins_data["inspector_name"],
                    notes=ins_data["notes"],
                )
            )

        created_count += 1

    session.commit()
    return created_count


if __name__ == "__main__":
    app_settings = Settings()
    app_settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    db_engine = create_db_engine(app_settings.database_url)
    init_db(db_engine)
    with Session(db_engine) as db_session:
        inserted = seed_sample_data(db_session, app_settings.uploads_dir)
        print(f"Seeded {inserted} sample road damage reports.")
