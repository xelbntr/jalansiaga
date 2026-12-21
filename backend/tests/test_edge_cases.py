"""Expanded edge-case tests for engine, scoring, validation, filters, and seeding."""

from datetime import date, timedelta
from io import BytesIO
import json
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image
import pytest
from sqlmodel import Session

from app.config import Settings
from app.database import create_db_engine, init_db
from app.engine import create_detector
from app.engine.onnx_detector import Yolo26OnnxDetector
from app.models import PriorityConfig, utcnow
from app.scoring import compute_auto_severity, compute_priority
from app.seed import seed_sample_data
from tests.conftest import make_test_image_bytes


class _FakeInput:
    def __init__(self, name: str = "images", shape: tuple[int, ...] = (1, 3, 640, 640)) -> None:
        self.name = name
        self.shape = shape


class _FakeSession:
    def __init__(self, output: np.ndarray) -> None:
        self._output = output

    def get_inputs(self) -> list[_FakeInput]:
        return [_FakeInput()]

    def run(self, _output_names, _feed_dict) -> list[np.ndarray]:
        return [self._output]


# ---------------------------------------------------------------------------
# Engine & Scoring edge cases
# ---------------------------------------------------------------------------


def test_compute_auto_severity_empty_and_all_rejected() -> None:
    factor_empty, tier_empty = compute_auto_severity([])
    assert factor_empty == 0.20
    assert tier_empty == "rendah"

    rejected_only = [
        SimpleNamespace(damage_class="D40", x1=0.1, y1=0.1, x2=0.8, y2=0.8, status="rejected")
    ]
    factor_rej, tier_rej = compute_auto_severity(rejected_only)
    assert factor_rej == 0.20
    assert tier_rej == "rendah"


@pytest.mark.parametrize(
    "damage_class,expected_min_factor,expected_tier",
    [
        ("D00", 0.42, "rendah"),
        ("D10", 0.50, "sedang"),
        ("D20", 0.66, "sedang"),
        ("D40", 0.80, "berat"),
    ],
)
def test_compute_auto_severity_each_rdd_class(
    damage_class: str, expected_min_factor: float, expected_tier: str
) -> None:
    tiny_box = [
        SimpleNamespace(
            damage_class=damage_class, x1=0.40, y1=0.40, x2=0.42, y2=0.42, status="active"
        )
    ]
    factor, tier = compute_auto_severity(tiny_box)
    assert factor >= expected_min_factor
    assert factor <= 1.0
    assert tier == expected_tier


def test_compute_auto_severity_caps_count_and_area_bonuses() -> None:
    many_large_d00 = [
        SimpleNamespace(damage_class="D00", x1=0.0, y1=0.0, x2=1.0, y2=1.0, status="active")
        for _ in range(10)
    ]
    # max_base=0.30 + conf_bonus 0.12 + area_bonus cap 0.14 + count_bonus cap 0.12 = 0.68 -> sedang
    factor, tier = compute_auto_severity(many_large_d00)
    assert factor == 0.68
    assert tier == "sedang"


def test_compute_priority_saturates_age_factor_above_cap() -> None:
    config = PriorityConfig(
        id=1, weight_severity=0.50, weight_traffic=0.30, weight_age=0.20, age_cap_days=30
    )
    now = utcnow()
    det = [SimpleNamespace(damage_class="D00", x1=0.4, y1=0.4, x2=0.45, y2=0.45, status="active")]
    bd_30 = compute_priority(det, None, "rendah", now - timedelta(days=30), config, now=now)
    bd_90 = compute_priority(det, None, "rendah", now - timedelta(days=90), config, now=now)
    assert bd_30.age_factor == 1.0
    assert bd_90.age_factor == 1.0
    assert bd_30.score == bd_90.score


def test_yolo26_onnx_detector_normalized_2d_empty_and_invalid_class() -> None:
    # 2D [N, 6] normalized [0..1] output on square 640x640 image
    preds_2d = np.array(
        [
            [0.10, 0.20, 0.30, 0.40, 0.55, 0.0],   # D00
            [0.20, 0.30, 0.60, 0.70, 0.88, 2.0],   # D20 (higher conf -> sorted first)
            [0.10, 0.10, 0.50, 0.50, 0.99, 99.0],  # Unknown class -> skipped
            [0.10, 0.10, 0.50, 0.50, 0.99, -1.0],  # Negative class -> skipped
        ],
        dtype=np.float32,
    )
    det = Yolo26OnnxDetector(
        model_path=Path("models/yolo26s.onnx"),
        confidence_threshold=0.25,
        session=_FakeSession(preds_2d),
    )
    res = det.detect(Image.new("RGB", (640, 640)))
    assert len(res.detections) == 2
    assert res.detections[0].damage_class == "D20"
    assert res.detections[1].damage_class == "D00"
    assert abs(res.detections[0].x1 - 0.2) < 1e-3

    # Empty output
    empty_det = Yolo26OnnxDetector(
        model_path=Path("models/yolo26s.onnx"),
        confidence_threshold=0.25,
        session=_FakeSession(np.zeros((1, 0, 6), dtype=np.float32)),
    )
    empty_res = empty_det.detect(Image.new("RGB", (640, 640)))
    assert empty_res.detections == []
    assert empty_res.suggested_severity == "rendah"


def test_create_detector_modes_and_corrupt_onnx_fallback(tmp_path: Path) -> None:
    # mock mode
    det_mock, status_mock = create_detector(Settings(engine_mode="mock"))
    assert det_mock.engine_name == "mock"
    assert status_mock.configured_mode == "mock"

    # onnx mode with missing file raises RuntimeError
    with pytest.raises(RuntimeError):
        create_detector(
            Settings(engine_mode="onnx", model_path=tmp_path / "missing.onnx")
        )

    # auto mode with corrupt .onnx falls back gracefully to MockDetector
    corrupt_model = tmp_path / "corrupt.onnx"
    corrupt_model.write_bytes(b"not-a-valid-onnx-protobuf")
    det_auto, status_auto = create_detector(
        Settings(engine_mode="auto", model_path=corrupt_model)
    )
    assert det_auto.engine_name == "mock"
    assert status_auto.model_exists is True
    assert status_auto.fallback_reason is not None


# ---------------------------------------------------------------------------
# API Validation, Upload, Filter, Lifecycle & Seeding edge cases
# ---------------------------------------------------------------------------


def test_detect_preview_validation_errors_and_exif_transpose(client) -> None:
    # Empty file -> 400
    r_empty = client.post(
        "/api/detect-preview",
        files={"image": ("empty.jpg", b"", "image/jpeg")},
    )
    assert r_empty.status_code == 400

    # Non-image bytes -> 400
    r_txt = client.post(
        "/api/detect-preview",
        files={"image": ("notes.txt", b"hello world", "text/plain")},
    )
    assert r_txt.status_code == 400

    # Invalid traffic_level -> 422
    r_traffic = client.post(
        "/api/detect-preview",
        files={"image": ("ok.jpg", make_test_image_bytes(), "image/jpeg")},
        data={"traffic_level": "super_padat"},
    )
    assert r_traffic.status_code == 422

    # Oversized payload (> 10 MB) -> 413
    oversized = b"0" * (10 * 1024 * 1024 + 10)
    r_big = client.post(
        "/api/detect-preview",
        files={"image": ("huge.jpg", oversized, "image/jpeg")},
    )
    assert r_big.status_code == 413

    # EXIF Orientation=6 (90 deg CW) on 400x200 image -> transposed to 200x400
    img = Image.new("RGB", (400, 200), (90, 90, 90))
    exif = img.getexif()
    exif[274] = 6  # Orientation tag: Rotate 90 CW
    buf = BytesIO()
    img.save(buf, format="JPEG", exif=exif)
    r_exif = client.post(
        "/api/detect-preview",
        files={"image": ("rotated.jpg", buf.getvalue(), "image/jpeg")},
    )
    assert r_exif.status_code == 200
    assert r_exif.json()["image_width"] == 200
    assert r_exif.json()["image_height"] == 400


def test_create_report_validation_and_sequential_codes(client) -> None:
    img_bytes = make_test_image_bytes()

    # Blank address -> 422
    r_blank_addr = client.post(
        "/api/reports",
        files={"image": ("a.jpg", img_bytes, "image/jpeg")},
        data={"latitude": "-6.2", "longitude": "106.8", "address": "   "},
    )
    assert r_blank_addr.status_code == 422

    # Out-of-range GPS -> 422
    r_bad_gps = client.post(
        "/api/reports",
        files={"image": ("a.jpg", img_bytes, "image/jpeg")},
        data={"latitude": "120.0", "longitude": "106.8", "address": "Jl. Uji"},
    )
    assert r_bad_gps.status_code == 422

    # Invalid detections_json -> 422
    r_bad_json = client.post(
        "/api/reports",
        files={"image": ("a.jpg", img_bytes, "image/jpeg")},
        data={
            "latitude": "-6.2",
            "longitude": "106.8",
            "address": "Jl. Uji",
            "detections_json": "{not-a-list}",
        },
    )
    assert r_bad_json.status_code == 422

    # Inverted bounding box (x2 <= x1) -> 422
    r_bad_box = client.post(
        "/api/reports",
        files={"image": ("a.jpg", img_bytes, "image/jpeg")},
        data={
            "latitude": "-6.2",
            "longitude": "106.8",
            "address": "Jl. Uji",
            "detections_json": json.dumps(
                [{"damage_class": "D40", "confidence": 0.9, "x1": 0.6, "y1": 0.2, "x2": 0.4, "y2": 0.5}]
            ),
        },
    )
    assert r_bad_box.status_code == 422

    # Valid report without detections_json runs detector automatically
    r1 = client.post(
        "/api/reports",
        files={"image": ("road1.jpg", img_bytes, "image/jpeg")},
        data={"latitude": "-6.21", "longitude": "106.81", "address": "Jl. Pertama"},
    )
    assert r1.status_code == 201
    r2 = client.post(
        "/api/reports",
        files={"image": ("road2.jpg", img_bytes, "image/jpeg")},
        data={"latitude": "-6.22", "longitude": "106.82", "address": "Jl. Kedua"},
    )
    assert r2.status_code == 201
    assert r1.json()["tracking_code"].endswith("-0001")
    assert r2.json()["tracking_code"].endswith("-0002")
    assert len(r1.json()["detections"]) >= 1


def test_verify_restore_delete_clear_severity_and_resolve_reopen(client) -> None:
    img_bytes = make_test_image_bytes()
    created = client.post(
        "/api/reports",
        files={"image": ("road.jpg", img_bytes, "image/jpeg")},
        data={
            "latitude": "-6.2",
            "longitude": "106.8",
            "address": "Jl. Verifikasi",
            "traffic_level": "tinggi",
            "detections_json": json.dumps(
                [{"damage_class": "D40", "confidence": 0.9, "x1": 0.2, "y1": 0.4, "x2": 0.5, "y2": 0.7}]
            ),
        },
    ).json()
    rid = created["id"]
    ai_id = created["detections"][0]["id"]

    # Reject AI box, add officer box, set verified_severity
    v1 = client.patch(
        f"/api/reports/{rid}/verify",
        json={
            "rejected_detection_ids": [ai_id],
            "added_detections": [
                {"damage_class": "D10", "confidence": 1.0, "x1": 0.1, "y1": 0.5, "x2": 0.8, "y2": 0.6}
            ],
            "verified_severity": "rendah",
            "status": "verified",
        },
    )
    assert v1.status_code == 200
    v1_body = v1.json()
    assert v1_body["verified_severity"] == "rendah"
    officer_id = next(d["id"] for d in v1_body["detections"] if d["source"] == "officer")

    # Restore AI box, delete officer box, clear verified_severity, resolve report
    v2 = client.patch(
        f"/api/reports/{rid}/verify",
        json={
            "restored_detection_ids": [ai_id],
            "deleted_detection_ids": [officer_id],
            "clear_verified_severity": True,
            "status": "resolved",
        },
    )
    assert v2.status_code == 200
    v2_body = v2.json()
    assert v2_body["verified_severity"] is None
    assert v2_body["resolved_at"] is not None
    assert len(v2_body["detections"]) == 1
    assert v2_body["detections"][0]["status"] == "active"

    # Reopen from resolved -> in_progress clears resolved_at
    v3 = client.patch(
        f"/api/reports/{rid}/verify",
        json={"status": "in_progress"},
    )
    assert v3.status_code == 200
    assert v3.json()["resolved_at"] is None

    # 404 on unknown report
    assert client.get("/api/reports/99999").status_code == 404
    assert client.patch("/api/reports/99999/verify", json={"status": "verified"}).status_code == 404


def test_inspections_validation_creation_and_404s(client) -> None:
    img_bytes = make_test_image_bytes()
    created = client.post(
        "/api/reports",
        files={"image": ("road.jpg", img_bytes, "image/jpeg")},
        data={"latitude": "-6.2", "longitude": "106.8", "address": "Jl. Inspeksi"},
    ).json()
    rid = created["id"]
    client.patch(f"/api/reports/{rid}/verify", json={"status": "verified"})

    # Missing scheduled_date on new inspection -> 422
    r_missing = client.post(f"/api/reports/{rid}/inspections", data={"inspector_name": "Budi"})
    assert r_missing.status_code == 422

    # Invalid condition_status -> 422
    next_day = (date.today() + timedelta(days=3)).isoformat()
    r_bad_cond = client.post(
        f"/api/reports/{rid}/inspections",
        data={"scheduled_date": next_day, "condition_status": "hancur"},
    )
    assert r_bad_cond.status_code == 422

    # Create valid scheduled inspection -> 201 and report transitions verified -> scheduled
    r_ok = client.post(
        f"/api/reports/{rid}/inspections",
        data={"scheduled_date": next_day, "inspector_name": "Petugas Andi"},
    )
    assert r_ok.status_code == 201
    assert r_ok.json()["report_status"] == "scheduled"
    assert r_ok.json()["is_overdue"] is False

    # Unknown inspection_id -> 404
    r_unk = client.post(
        f"/api/reports/{rid}/inspections",
        data={"inspection_id": "99999", "condition_status": "stabil"},
    )
    assert r_unk.status_code == 404

    # Unknown report_id -> 404
    r_unk_rep = client.post(
        "/api/reports/99999/inspections",
        data={"scheduled_date": next_day},
    )
    assert r_unk_rep.status_code == 404


def test_seeded_filters_search_static_uploads_and_resolved_freeze(seeded_client) -> None:
    # Search by address (Bandung -> Antapani & Pasteur)
    r_bandung = seeded_client.get("/api/reports?search=Bandung")
    assert r_bandung.status_code == 200
    assert len(r_bandung.json()) == 2

    # Comma-separated status & ascending created_at sort
    r_multi = seeded_client.get(
        "/api/reports?status=pending_verification,resolved&sort_by=created_at&order=asc"
    )
    assert r_multi.status_code == 200
    rows = r_multi.json()
    assert len(rows) == 4
    created_dates = [r["created_at"] for r in rows]
    assert created_dates == sorted(created_dates)

    # Filter by traffic_level & priority_tier
    r_kritis = seeded_client.get("/api/reports?traffic_level=tinggi&priority_tier=kritis")
    assert r_kritis.status_code == 200
    assert all(
        r["traffic_level"] == "tinggi" and r["priority_tier"] == "kritis"
        for r in r_kritis.json()
    )

    # Static upload serving works for seeded sample photo
    sample_img = seeded_client.get("/uploads/samples/sample_d40_sudirman.jpg")
    assert sample_img.status_code == 200
    assert sample_img.headers["content-type"].startswith("image/")

    # Resolved report score stays frozen when priority weights change
    resolved_before = seeded_client.get("/api/reports?status=resolved").json()[0]
    put_resp = seeded_client.put(
        "/api/settings/priority",
        json={
            "weight_severity": 0.10,
            "weight_traffic": 0.80,
            "weight_age": 0.10,
            "age_cap_days": 15,
        },
    )
    assert put_resp.status_code == 200
    assert put_resp.json()["recalculated_count"] == 7
    resolved_after = seeded_client.get("/api/reports?status=resolved").json()[0]
    assert resolved_after["priority_score"] == resolved_before["priority_score"]


def test_priority_settings_validation_and_seeder_idempotency(client, tmp_path: Path) -> None:
    # Negative weight -> 422
    assert (
        client.put(
            "/api/settings/priority",
            json={"weight_severity": -0.1, "weight_traffic": 0.6, "weight_age": 0.5, "age_cap_days": 30},
        ).status_code
        == 422
    )
    # age_cap_days = 0 -> 422
    assert (
        client.put(
            "/api/settings/priority",
            json={"weight_severity": 0.5, "weight_traffic": 0.3, "weight_age": 0.2, "age_cap_days": 0},
        ).status_code
        == 422
    )

    # Seeder idempotency check
    db_path = tmp_path / "idem.db"
    uploads = tmp_path / "idem_uploads"
    engine = create_db_engine(f"sqlite:///{db_path.as_posix()}")
    try:
        init_db(engine)
        with Session(engine) as session:
            first = seed_sample_data(session, uploads)
            second = seed_sample_data(session, uploads)
            assert first == 8
            assert second == 0
    finally:
        engine.dispose()


@pytest.mark.parametrize(
    "score,expected_tier",
    [
        (100.0, "kritis"),
        (75.0, "kritis"),
        (74.99, "tinggi"),
        (55.0, "tinggi"),
        (54.99, "sedang"),
        (35.0, "sedang"),
        (34.99, "rendah"),
        (0.0, "rendah"),
    ],
)
def test_priority_tier_exact_boundaries(score: float, expected_tier: str) -> None:
    from app.scoring import priority_tier_for_score

    assert priority_tier_for_score(score) == expected_tier


def test_complete_inspection_clears_next_inspection_date_and_stats_update(client) -> None:
    img_bytes = make_test_image_bytes()
    created = client.post(
        "/api/reports",
        files={"image": ("road.jpg", img_bytes, "image/jpeg")},
        data={
            "latitude": "-6.2",
            "longitude": "106.8",
            "address": "Jl. Kalibrasi Stats",
            "traffic_level": "tinggi",
        },
    ).json()
    rid = created["id"]

    # Schedule overdue inspection (2 days ago) -> overdue count should increment
    two_days_ago = (date.today() - timedelta(days=2)).isoformat()
    ins_resp = client.post(
        f"/api/reports/{rid}/inspections",
        data={"scheduled_date": two_days_ago, "inspector_name": "Petugas Lama"},
    )
    assert ins_resp.status_code == 201
    ins_id = ins_resp.json()["id"]
    assert ins_resp.json()["is_overdue"] is True

    stats_before = client.get("/api/reports/stats").json()
    assert stats_before["overdue_inspections_count"] == 1
    assert stats_before["pending_verification_count"] == 1

    # Complete the overdue inspection -> next_inspection_date becomes None and overdue count becomes 0
    done_resp = client.post(
        f"/api/reports/{rid}/inspections",
        data={
            "inspection_id": str(ins_id),
            "condition_status": "memburuk",
            "notes": "Lubang melebar setelah hujan.",
        },
    )
    assert done_resp.status_code == 200
    assert done_resp.json()["is_overdue"] is False

    detail = client.get(f"/api/reports/{rid}").json()
    assert detail["next_inspection_date"] is None

    stats_after = client.get("/api/reports/stats").json()
    assert stats_after["overdue_inspections_count"] == 0

    # Reject report -> drops out of active_reports
    rej = client.patch(f"/api/reports/{rid}/verify", json={"status": "rejected"})
    assert rej.status_code == 200
    stats_rej = client.get("/api/reports/stats").json()
    assert stats_rej["active_reports"] == 0
    assert stats_rej["by_status"]["rejected"] == 1

