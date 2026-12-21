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


def test_yolo26_onnx_detector_raw_head_with_nms() -> None:
    # Raw Ultralytics head [1, 4+4, N] where rows are [cx, cy, w, h, D00, D10, D20, D40].
    # Two overlapping D40 candidates + one distinct D20 candidate + one below-threshold candidate.
    raw = np.zeros((1, 8, 12), dtype=np.float32)
    # Candidate 0: D40 centered at (320, 320), size (320, 160) -> x1=160..480, y1=240..400
    raw[0, :, 0] = [320.0, 320.0, 320.0, 160.0, 0.01, 0.02, 0.03, 0.88]
    # Candidate 1: Overlapping D40 (should be suppressed by NMS)
    raw[0, :, 1] = [322.0, 321.0, 318.0, 158.0, 0.01, 0.01, 0.02, 0.72]
    # Candidate 2: Separate D20
    raw[0, :, 2] = [80.0, 200.0, 80.0, 80.0, 0.02, 0.01, 0.65, 0.03]
    # Candidate 3: Below threshold
    raw[0, :, 3] = [500.0, 200.0, 60.0, 60.0, 0.10, 0.05, 0.02, 0.01]

    detector = Yolo26OnnxDetector(
        model_path=Path("models/yolo26.onnx"),
        confidence_threshold=0.25,
        session=_FakeOnnxSession(raw),
    )
    img = Image.new("RGB", (800, 400), (60, 60, 60))
    res = detector.detect(img)

    assert len(res.detections) == 2
    assert res.detections[0].damage_class == "D40"
    assert abs(res.detections[0].x1 - 0.25) < 1e-3
    assert abs(res.detections[0].x2 - 0.75) < 1e-3
    assert res.detections[1].damage_class == "D20"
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

    # D40 max_base=0.68, conf=1.0 -> 0.12, area=0.09 -> 0.0405 => severity_factor=0.8405
    # traffic tinggi=1.0, 15/30 days=0.5 => 100 * (0.5*0.8405 + 0.3*1.0 + 0.2*0.5) = 82.03
    breakdown = compute_priority(
        detections=dets,
        verified_severity=None,
        traffic_level="tinggi",
        created_at=now - timedelta(days=15),
        config=config,
        now=now,
    )
    assert breakdown.score == 82.03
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


def test_scoring_differentiates_damage_classes_areas_and_confidences() -> None:
    config = PriorityConfig(
        id=1,
        weight_severity=0.50,
        weight_traffic=0.30,
        weight_age=0.20,
        age_cap_days=30,
    )
    now = utcnow()
    small_low_conf_d40 = [
        SimpleNamespace(
            damage_class="D40", confidence=0.30, x1=0.40, y1=0.50, x2=0.48, y2=0.58, status="active"
        )
    ]
    large_high_conf_d40 = [
        SimpleNamespace(
            damage_class="D40", confidence=0.90, x1=0.20, y1=0.40, x2=0.70, y2=0.80, status="active"
        ),
        SimpleNamespace(
            damage_class="D20", confidence=0.75, x1=0.05, y1=0.50, x2=0.25, y2=0.75, status="active"
        ),
    ]
    d20_only = [
        SimpleNamespace(
            damage_class="D20", confidence=0.61, x1=0.05, y1=0.10, x2=0.50, y2=0.80, status="active"
        )
    ]
    d00_only = [
        SimpleNamespace(
            damage_class="D00", confidence=0.55, x1=0.30, y1=0.40, x2=0.45, y2=0.75, status="active"
        )
    ]

    bd_small = compute_priority(small_low_conf_d40, None, "sedang", now, config, now=now)
    bd_large = compute_priority(large_high_conf_d40, None, "sedang", now, config, now=now)
    bd_d20 = compute_priority(d20_only, None, "sedang", now, config, now=now)
    bd_d00 = compute_priority(d00_only, None, "sedang", now, config, now=now)

    # All four fixtures produce distinct scores below the old 69.5 saturation ceiling
    # (except large high-conf multi-damage, which legitimately exceeds it).
    assert bd_d00.score < bd_small.score < bd_d20.score < bd_large.score
    assert bd_small.score < 69.5
    assert bd_d20.score < 69.5
    assert len({bd_d00.score, bd_d20.score, bd_small.score, bd_large.score}) == 4


def test_yolo26_per_class_thresholds_and_nested_crack_suppression() -> None:
    # Normalized [1, N, 6] output on 640x640 image
    preds = np.array(
        [
            [
                [0.20, 0.20, 0.50, 0.50, 0.27, 3.0],  # D40 at 0.27 -> KEEP (threshold 0.25)
                [0.60, 0.20, 0.85, 0.50, 0.27, 2.0],  # D20 at 0.27 -> DROP (threshold 0.32)
                [0.60, 0.55, 0.85, 0.80, 0.35, 0.0],  # D00 at 0.35 -> DROP (threshold 0.36)
                [0.05, 0.55, 0.20, 0.80, 0.33, 1.0],  # D10 at 0.33 -> DROP (threshold 0.34)
                [0.05, 0.05, 0.45, 0.45, 0.65, 2.0],  # D20 parent at 0.65 -> KEEP
                [0.10, 0.10, 0.30, 0.30, 0.50, 0.0],  # D00 fully inside D20 parent -> SUPPRESS
                [0.10, 0.12, 0.28, 0.22, 0.48, 1.0],  # D10 fully inside D20 parent -> SUPPRESS
                [0.70, 0.55, 0.90, 0.90, 0.52, 0.0],  # Standalone D00 -> KEEP
            ]
        ],
        dtype=np.float32,
    )
    detector = Yolo26OnnxDetector(
        model_path=Path("models/yolo26.onnx"),
        confidence_threshold=0.25,
        session=_FakeOnnxSession(preds),
    )
    res = detector.detect(Image.new("RGB", (640, 640)))

    kept = [(d.damage_class, round(d.confidence, 2)) for d in res.detections]
    assert kept == [("D20", 0.65), ("D00", 0.52), ("D40", 0.27)]
