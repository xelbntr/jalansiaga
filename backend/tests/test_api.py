"""End-to-end REST API tests covering all Phase 1 endpoints and workflows."""

from datetime import date, timedelta
import json

from tests.conftest import make_test_image_bytes


def test_health_and_detect_preview_do_not_persist_report(client) -> None:
    health = client.get("/api/health")
    assert health.status_code == 200
    body = health.json()
    assert body["status"] == "ok"
    assert body["active_engine"] == "mock"
    assert body["database_ok"] is True
    assert body["report_count"] == 0

    img_bytes = make_test_image_bytes()
    preview = client.post(
        "/api/detect-preview",
        files={"image": ("jalan.jpg", img_bytes, "image/jpeg")},
        data={"traffic_level": "tinggi"},
    )
    assert preview.status_code == 200
    p_data = preview.json()
    assert p_data["engine"] == "mock"
    assert len(p_data["detections"]) >= 1
    assert 0.0 <= p_data["preview_priority_score"] <= 100.0

    # Ensure preview did not write to reports table
    reports = client.get("/api/reports")
    assert reports.status_code == 200
    assert reports.json() == []


def test_report_lifecycle_verification_inspections_and_settings(client) -> None:
    img_bytes = make_test_image_bytes(color=(75, 78, 84))
    pre_dets = [
        {
            "damage_class": "D40",
            "confidence": 0.92,
            "x1": 0.25,
            "y1": 0.50,
            "x2": 0.55,
            "y2": 0.78,
        }
    ]
    create_resp = client.post(
        "/api/reports",
        files={"image": ("lubang.jpg", img_bytes, "image/jpeg")},
        data={
            "latitude": "-6.2246",
            "longitude": "106.8087",
            "address": "Jl. Sudirman No. 10, Jakarta",
            "traffic_level": "tinggi",
            "reporter_name": "Warga Uji",
            "detections_json": json.dumps(pre_dets),
        },
    )
    assert create_resp.status_code == 201
    created = create_resp.json()
    report_id = created["id"]
    tracking_code = created["tracking_code"]
    assert tracking_code.startswith("JS-")
    assert created["status"] == "pending_verification"
    assert len(created["detections"]) == 1
    ai_det_id = created["detections"][0]["id"]

    # Public tracking lookup (case-insensitive)
    track_resp = client.get(f"/api/reports/track/{tracking_code.lower()}")
    assert track_resp.status_code == 200
    assert track_resp.json()["tracking_code"] == tracking_code

    missing_track = client.get("/api/reports/track/JS-2026-9999")
    assert missing_track.status_code == 404

    # Officer Human-in-the-Loop verification: reject AI box, add officer box, override severity, schedule
    next_week = (date.today() + timedelta(days=7)).isoformat()
    verify_resp = client.patch(
        f"/api/reports/{report_id}/verify",
        json={
            "verified_severity": "sedang",
            "traffic_level": "sedang",
            "status": "scheduled",
            "officer_notes": "Perlu penambalan hotmix dalam minggu ini.",
            "next_inspection_date": next_week,
            "rejected_detection_ids": [ai_det_id],
            "added_detections": [
                {
                    "damage_class": "D20",
                    "confidence": 1.0,
                    "x1": 0.15,
                    "y1": 0.45,
                    "x2": 0.65,
                    "y2": 0.72,
                }
            ],
        },
    )
    assert verify_resp.status_code == 200
    verified = verify_resp.json()
    assert verified["status"] == "scheduled"
    assert verified["verified_severity"] == "sedang"
    assert verified["verified_at"] is not None
    assert len(verified["detections"]) == 2
    assert any(d["status"] == "rejected" for d in verified["detections"])
    assert any(d["source"] == "officer" and d["status"] == "active" for d in verified["detections"])
    assert len(verified["inspections"]) == 1
    inspection_id = verified["inspections"][0]["id"]

    # Public tracking hides rejected boxes
    track_after = client.get(f"/api/reports/track/{tracking_code}")
    assert track_after.status_code == 200
    assert len(track_after.json()["detections"]) == 1
    assert track_after.json()["detections"][0]["source"] == "officer"

    # List inspections upcoming
    upcoming_ins = client.get("/api/inspections?filter=upcoming")
    assert upcoming_ins.status_code == 200
    assert len(upcoming_ins.json()) == 1

    # Complete inspection with follow-up photo
    followup_bytes = make_test_image_bytes(color=(45, 48, 52))
    complete_ins = client.post(
        f"/api/reports/{report_id}/inspections",
        files={"followup_image": ("perbaikan.jpg", followup_bytes, "image/jpeg")},
        data={
            "inspection_id": str(inspection_id),
            "condition_status": "membaik",
            "inspector_name": "Petugas Budi",
            "notes": "Tambalan sudah rata.",
        },
    )
    assert complete_ins.status_code == 200
    ins_data = complete_ins.json()
    assert ins_data["condition_status"] == "membaik"
    assert ins_data["followup_image_path"].startswith("inspections/")

    completed_list = client.get("/api/inspections?filter=completed")
    assert completed_list.status_code == 200
    assert len(completed_list.json()) == 1

    # Update priority weights -> invalid sum returns 422
    bad_weights = client.put(
        "/api/settings/priority",
        json={
            "weight_severity": 0.5,
            "weight_traffic": 0.5,
            "weight_age": 0.5,
            "age_cap_days": 30,
        },
    )
    assert bad_weights.status_code == 422

    # Valid weight update recalculates active report score
    score_before = verified["priority_score"]
    good_weights = client.put(
        "/api/settings/priority",
        json={
            "weight_severity": 0.70,
            "weight_traffic": 0.20,
            "weight_age": 0.10,
            "age_cap_days": 30,
        },
    )
    assert good_weights.status_code == 200
    assert good_weights.json()["recalculated_count"] == 1

    detail_after = client.get(f"/api/reports/{report_id}").json()
    assert detail_after["priority_score"] != score_before


def test_seeded_dataset_stats_filters_and_sorting(seeded_client) -> None:
    stats = seeded_client.get("/api/reports/stats")
    assert stats.status_code == 200
    s_data = stats.json()
    assert s_data["total_reports"] == 8
    assert s_data["active_reports"] == 7
    assert s_data["overdue_inspections_count"] >= 1

    reports = seeded_client.get("/api/reports?sort_by=priority_score&order=desc")
    assert reports.status_code == 200
    rows = reports.json()
    assert len(rows) == 8
    scores = [r["priority_score"] for r in rows]
    assert scores == sorted(scores, reverse=True)

    # Filter by damage class D40 and active status
    d40_active = seeded_client.get("/api/reports?status=active&damage_class=D40")
    assert d40_active.status_code == 200
    for row in d40_active.json():
        assert "D40" in row["damage_classes"]
        assert row["status"] != "resolved"

    # Overdue inspections filter
    overdue = seeded_client.get("/api/inspections?filter=overdue")
    assert overdue.status_code == 200
    assert len(overdue.json()) >= 1
    assert all(item["is_overdue"] is True for item in overdue.json())
