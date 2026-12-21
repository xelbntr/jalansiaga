"""Detector factory resolving mock, onnx, or auto engine mode."""

from dataclasses import dataclass

from app.config import Settings
from app.engine.base import RoadDamageDetector
from app.engine.mock_detector import MockDetector
from app.engine.onnx_detector import Yolo26OnnxDetector


@dataclass(frozen=True)
class EngineStatus:
    """Metadata describing the resolved detector and any fallback reason."""

    configured_mode: str
    active_engine: str
    model_path: str
    model_exists: bool
    fallback_reason: str | None = None


def create_detector(settings: Settings) -> tuple[RoadDamageDetector, EngineStatus]:
    """Instantiate the configured RoadDamageDetector based on ENGINE_MODE."""
    model_exists = settings.model_path.is_file()
    mode = settings.engine_mode

    if mode == "mock":
        detector = MockDetector()
        return detector, EngineStatus(
            configured_mode=mode,
            active_engine=detector.engine_name,
            model_path=str(settings.model_path),
            model_exists=model_exists,
            fallback_reason=None,
        )

    if mode == "onnx":
        if not model_exists:
            raise RuntimeError(
                f"ENGINE_MODE=onnx requires model file at {settings.model_path}"
            )
        detector = Yolo26OnnxDetector(
            model_path=settings.model_path,
            confidence_threshold=settings.confidence_threshold,
            class_confidence_thresholds=settings.class_confidence_thresholds,
            nested_containment_threshold=settings.nested_crack_containment_threshold,
        )
        return detector, EngineStatus(
            configured_mode=mode,
            active_engine=detector.engine_name,
            model_path=str(settings.model_path),
            model_exists=True,
            fallback_reason=None,
        )

    # mode == "auto"
    if model_exists:
        try:
            detector = Yolo26OnnxDetector(
                model_path=settings.model_path,
                confidence_threshold=settings.confidence_threshold,
                class_confidence_thresholds=settings.class_confidence_thresholds,
                nested_containment_threshold=settings.nested_crack_containment_threshold,
            )
            return detector, EngineStatus(
                configured_mode=mode,
                active_engine=detector.engine_name,
                model_path=str(settings.model_path),
                model_exists=True,
                fallback_reason=None,
            )
        except Exception as exc:
            detector = MockDetector()
            return detector, EngineStatus(
                configured_mode=mode,
                active_engine=detector.engine_name,
                model_path=str(settings.model_path),
                model_exists=True,
                fallback_reason=f"Failed to load ONNX model ({exc}); using MockDetector",
            )

    detector = MockDetector()
    return detector, EngineStatus(
        configured_mode=mode,
        active_engine=detector.engine_name,
        model_path=str(settings.model_path),
        model_exists=False,
        fallback_reason="Model file not found; using MockDetector",
    )
