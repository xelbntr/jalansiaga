"""Deterministic mock detector for development and weight-free testing."""

import hashlib
import time

from PIL import Image

from app.engine.base import (
    CLASS_INDEX_TO_CODE,
    DetectionItem,
    DetectionResult,
    RoadDamageDetector,
)
from app.scoring import compute_auto_severity


class MockDetector(RoadDamageDetector):
    """Hashes input image bytes deterministically to synthesize realistic road damage boxes."""

    @property
    def engine_name(self) -> str:
        return "mock"

    def detect(
        self, image: Image.Image, image_bytes: bytes | None = None
    ) -> DetectionResult:
        start = time.perf_counter()
        rgb = image.convert("RGB")
        width, height = rgb.size

        payload = image_bytes if image_bytes is not None else rgb.tobytes()
        digest = hashlib.sha256(payload).digest()

        # Produce 1 to 3 detections positioned in typical lower/mid road region.
        count = 1 + (digest[0] % 3)
        detections: list[DetectionItem] = []

        # Bias slightly toward common severe classes while preserving all 4 RDD2022 classes.
        class_pool = ("D40", "D20", "D10", "D00", "D40", "D20")

        for idx in range(count):
            offset = (idx * 7) % 24
            cls_byte = digest[1 + offset]
            if idx == 0:
                damage_class = class_pool[cls_byte % len(class_pool)]
            else:
                damage_class = CLASS_INDEX_TO_CODE[cls_byte % len(CLASS_INDEX_TO_CODE)]

            x1 = round(0.10 + (digest[2 + offset] / 255.0) * 0.48, 4)
            y1 = round(0.38 + (digest[3 + offset] / 255.0) * 0.34, 4)
            box_w = round(0.16 + (digest[4 + offset] / 255.0) * 0.24, 4)
            box_h = round(0.12 + (digest[5 + offset] / 255.0) * 0.18, 4)

            x2 = round(min(0.96, x1 + box_w), 4)
            y2 = round(min(0.96, y1 + box_h), 4)
            if x2 <= x1 + 0.05:
                x1 = max(0.04, round(x2 - 0.12, 4))
            if y2 <= y1 + 0.05:
                y1 = max(0.04, round(y2 - 0.10, 4))

            confidence = round(0.68 + (digest[6 + offset] / 255.0) * 0.26, 4)

            detections.append(
                DetectionItem(
                    damage_class=damage_class,
                    confidence=confidence,
                    x1=x1,
                    y1=y1,
                    x2=x2,
                    y2=y2,
                )
            )

        detections.sort(key=lambda item: item.confidence, reverse=True)
        _, suggested_severity = compute_auto_severity(detections)
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)

        return DetectionResult(
            engine=self.engine_name,
            inference_ms=elapsed_ms,
            image_width=width,
            image_height=height,
            detections=detections,
            suggested_severity=suggested_severity,
        )
