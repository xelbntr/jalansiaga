"""CPU ONNX Runtime detector for NMS-free YOLO26 road damage models."""

from pathlib import Path
import time
from typing import Any

import numpy as np
import onnxruntime as ort
from PIL import Image

from app.engine.base import (
    CLASS_INDEX_TO_CODE,
    DetectionItem,
    DetectionResult,
    RoadDamageDetector,
)
from app.scoring import compute_auto_severity


class Yolo26OnnxDetector(RoadDamageDetector):
    """Inference wrapper for YOLO26 exported with nms=False ([1, N, 6])."""

    def __init__(
        self,
        model_path: Path,
        confidence_threshold: float = 0.25,
        imgsz: int = 640,
        session: Any | None = None,
    ) -> None:
        self.model_path = Path(model_path)
        self.confidence_threshold = confidence_threshold
        self._session = session or ort.InferenceSession(
            str(self.model_path),
            providers=["CPUExecutionProvider"],
        )

        inputs = self._session.get_inputs()
        self.input_name = inputs[0].name
        shape = inputs[0].shape
        if len(shape) >= 4 and isinstance(shape[2], int) and shape[2] > 0:
            self.imgsz = int(shape[2])
        else:
            self.imgsz = imgsz

        self._engine_label = f"{self.model_path.stem}-onnx"

    @property
    def engine_name(self) -> str:
        return self._engine_label

    def preprocess(self, image: Image.Image) -> tuple[np.ndarray, float, float, float]:
        """Letterbox resize to (imgsz, imgsz) RGB float32 NCHW [0..1]."""
        rgb = image.convert("RGB")
        orig_w, orig_h = rgb.size
        target = self.imgsz

        scale = min(target / orig_w, target / orig_h)
        new_w = max(1, int(round(orig_w * scale)))
        new_h = max(1, int(round(orig_h * scale)))

        resized = rgb.resize((new_w, new_h), Image.Resampling.BILINEAR)
        canvas = Image.new("RGB", (target, target), (114, 114, 114))
        pad_x = (target - new_w) / 2.0
        pad_y = (target - new_h) / 2.0
        canvas.paste(resized, (int(round(pad_x)), int(round(pad_y))))

        arr = np.asarray(canvas, dtype=np.float32) / 255.0
        arr = np.transpose(arr, (2, 0, 1))
        tensor = np.expand_dims(arr, axis=0)
        return tensor, scale, float(int(round(pad_x))), float(int(round(pad_y)))

    def postprocess(
        self,
        raw_output: np.ndarray,
        orig_w: int,
        orig_h: int,
        scale: float,
        pad_x: float,
        pad_y: float,
    ) -> list[DetectionItem]:
        """Parse YOLO26 end-to-end [1, N, 6] or [N, 6] predictions into normalized boxes."""
        preds = np.asarray(raw_output, dtype=np.float32)
        if preds.ndim == 3:
            preds = preds[0]
        if preds.size == 0:
            return []
        if preds.ndim != 2 or preds.shape[1] < 6:
            raise ValueError(f"Unexpected YOLO26 ONNX output shape: {preds.shape}")

        # Detect whether box coordinates were emitted normalized to [0..1] or in pixels.
        coords = preds[:, :4]
        normalized_input = bool(np.all(np.abs(coords) <= 1.5))

        detections: list[DetectionItem] = []
        for row in preds:
            x1, y1, x2, y2, conf, cls_val = [float(v) for v in row[:6]]
            if conf < self.confidence_threshold:
                continue

            cls_idx = int(round(cls_val))
            if cls_idx < 0 or cls_idx >= len(CLASS_INDEX_TO_CODE):
                continue

            if normalized_input:
                x1 *= self.imgsz
                y1 *= self.imgsz
                x2 *= self.imgsz
                y2 *= self.imgsz

            # Unscale from letterboxed canvas back to original image pixels, then normalize.
            ox1 = (x1 - pad_x) / scale
            oy1 = (y1 - pad_y) / scale
            ox2 = (x2 - pad_x) / scale
            oy2 = (y2 - pad_y) / scale

            nx1 = max(0.0, min(1.0, ox1 / orig_w))
            ny1 = max(0.0, min(1.0, oy1 / orig_h))
            nx2 = max(0.0, min(1.0, ox2 / orig_w))
            ny2 = max(0.0, min(1.0, oy2 / orig_h))

            if nx2 <= nx1 or ny2 <= ny1:
                continue

            detections.append(
                DetectionItem(
                    damage_class=CLASS_INDEX_TO_CODE[cls_idx],
                    confidence=round(min(1.0, max(0.0, conf)), 4),
                    x1=round(nx1, 4),
                    y1=round(ny1, 4),
                    x2=round(nx2, 4),
                    y2=round(ny2, 4),
                )
            )

        detections.sort(key=lambda item: item.confidence, reverse=True)
        return detections

    def detect(
        self, image: Image.Image, image_bytes: bytes | None = None
    ) -> DetectionResult:
        del image_bytes
        start = time.perf_counter()
        orig_w, orig_h = image.size
        tensor, scale, pad_x, pad_y = self.preprocess(image)
        outputs = self._session.run(None, {self.input_name: tensor})
        detections = self.postprocess(outputs[0], orig_w, orig_h, scale, pad_x, pad_y)
        _, suggested_severity = compute_auto_severity(detections)
        elapsed_ms = round((time.perf_counter() - start) * 1000.0, 2)

        return DetectionResult(
            engine=self.engine_name,
            inference_ms=elapsed_ms,
            image_width=orig_w,
            image_height=orig_h,
            detections=detections,
            suggested_severity=suggested_severity,
        )
