"""Unit tests for MockDetector, Yolo26OnnxDetector, and priority scoring."""

from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace

import numpy as np
from PIL import Image

from app.config import Settings
from app.engine import create_detector
from app.engine.mock_detector import MockDetector
from app.engine.onnx_detector import Yolo26OnnxDetector
from app.models import PriorityConfig, utcnow
from app.scoring import compute_auto_severity, compute_priority, priority_tier_for_score


class _FakeInputInfo:
    def __init__(self, name: str = "images", shape: tuple[int, ...] = (1, 3, 640, 640)) -> None:
        self.name = name
        self.shape = shape


class _FakeOnnxSession:
    def __init__(self, output: np.ndarray) -> None:
        self._output = output

    def get_inputs(self) -> list[_FakeInputInfo]:
        return [_FakeInputInfo()]

    def run(self, _output_names, feed_dict: dict[str, np.ndarray]) -> list[np.ndarray]:
        assert "images" in feed_dict
        assert feed_dict["images"].shape == (1, 3, 640, 640)
        assert feed_dict["images"].dtype == np.float32
        return [self._output]


def test_mock_detector_is_deterministic_and_bounded() -> None:
    detector = MockDetector()
    img = Image.new("RGB", (640, 480), (70, 74, 80))
    res1 = detector.detect(img, b"sample-road-bytes-123")
    res2 = detector.detect(img, b"sample-road-bytes-123")

    assert res1.engine == "mock"
    assert 1 <= len(res1.detections) <= 3
    assert res1.detections == res2.detections
    for det in res1.detections:
        assert det.damage_class in {"D00", "D10", "D20", "D40"}
        assert 0.0 <= det.x1 < det.x2 <= 1.0
        assert 0.0 <= det.y1 < det.y2 <= 1.0
        assert 0.0 <= det.confidence <= 1.0


def test_yolo26_onnx_detector_letterbox_and_nms_free_postprocess() -> None:
    # Original image 800x400 -> scale = 640/800 = 0.8, new_h = 320, pad_y = 160, pad_x = 0.
    # Box in 640x640 letterbox coords: x1=160..480 (200..600 in 800w -> 0.25..0.75),
    # y1=240..400 ((240-160)/0.8=100..(400-160)/0.8=300 in 400h -> 0.25..0.75).
    fake_output = np.array(
        [
            [
                [160.0, 240.0, 480.0, 400.0, 0.91, 3.0],  # D40 above threshold
                [50.0, 200.0, 150.0, 260.0, 0.12, 0.0],   # Below 0.25 threshold
                [0.0, 0.0, 0.0, 0.0, 0.80, 1.0],          # Degenerate zero-area box
            ]
        ],
        dtype=np.float32,
    )
    detector = Yolo26OnnxDetector(
        model_path=Path("models/yolo26n.onnx"),
        confidence_threshold=0.25,
        session=_FakeOnnxSession(fake_output),
    )
    img = Image.new("RGB", (800, 400), (60, 60, 60))
    res = detector.detect(img)

    assert res.engine == "yolo26n-onnx"
    assert len(res.detections) == 1
    det = res.detections[0]
    assert det.damage_class == "D40"
    assert abs(det.x1 - 0.25) < 1e-3
    assert abs(det.y1 - 0.25) < 1e-3
    assert abs(det.x2 - 0.75) < 1e-3
    assert abs(det.y2 - 0.75) < 1e-3
    assert res.suggested_severity == "berat"


def test_auto_engine_falls_back_to_mock_when_missing(tmp_path: Path) -> None:
    cfg = Settings(
        engine_mode="auto",
        model_path=tmp_path / "does_not_exist.onnx",
    )
    detector, status = create_detector(cfg)
    assert detector.engine_name == "mock"
    assert status.active_engine == "mock"
    assert status.model_exists is False
    assert status.fallback_reason is not None


def test_scoring_algorithm_factors_and_officer_override() -> None:
    config = PriorityConfig(
        id=1,
        weight_severity=0.50,
        weight_traffic=0.30,
        weight_age=0.20,
        age_cap_days=30,
    )
    now = utcnow()
    dets = [
        SimpleNamespace(damage_class="D40", x1=0.2, y1=0.4, x2=0.5, y2=0.7, status="active"),
        SimpleNamespace(damage_class="D00", x1=0.1, y1=0.3, x2=0.2, y2=0.8, status="rejected"),
    ]
    _, sev = compute_auto_severity(dets)
    assert sev == "berat"

    # D40 max_base=1.0, active count=1 -> severity_factor=1.0, traffic tinggi=1.0, 15/30 days=0.5
    breakdown = compute_priority(
        detections=dets,
        verified_severity=None,
        traffic_level="tinggi",
        created_at=now - timedelta(days=15),
        config=config,
        now=now,
    )
    assert breakdown.score == 90.0
    assert breakdown.tier == "kritis"

    # Officer overrides severity to rendah (0.35), traffic rendah (0.30), age 0 -> 0.5*0.35 + 0.3*0.30 = 26.5
    overridden = compute_priority(
        detections=dets,
        verified_severity="rendah",
        traffic_level="rendah",
        created_at=now,
        config=config,
        now=now,
    )
    assert overridden.score == 26.5
    assert overridden.tier == "rendah"
    assert priority_tier_for_score(75.0) == "kritis"
    assert priority_tier_for_score(55.0) == "tinggi"
    assert priority_tier_for_score(35.0) == "sedang"
    assert priority_tier_for_score(34.9) == "rendah"
