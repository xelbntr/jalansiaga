"""Swappable RoadDamageDetector interface and shared detection schemas."""

from abc import ABC, abstractmethod
from typing import Literal

from PIL import Image
from pydantic import BaseModel, Field

DamageClass = Literal["D00", "D10", "D20", "D40"]
SeverityLevel = Literal["rendah", "sedang", "berat"]

CLASS_INDEX_TO_CODE: tuple[DamageClass, ...] = ("D00", "D10", "D20", "D40")


class DetectionItem(BaseModel):
    """Single road damage detection in normalized [0..1] image coordinates."""

    damage_class: DamageClass
    confidence: float = Field(ge=0.0, le=1.0)
    x1: float = Field(ge=0.0, le=1.0)
    y1: float = Field(ge=0.0, le=1.0)
    x2: float = Field(ge=0.0, le=1.0)
    y2: float = Field(ge=0.0, le=1.0)


class DetectionResult(BaseModel):
    """Unified detector output consumed by preview and report submission routes."""

    engine: str
    inference_ms: float
    image_width: int
    image_height: int
    detections: list[DetectionItem]
    suggested_severity: SeverityLevel


class RoadDamageDetector(ABC):
    """Abstract base class for road damage inference engines."""

    @property
    @abstractmethod
    def engine_name(self) -> str:
        """Return human/API identifier for the active detector implementation."""

    @abstractmethod
    def detect(
        self, image: Image.Image, image_bytes: bytes | None = None
    ) -> DetectionResult:
        """Run road damage detection on an RGB PIL Image."""
