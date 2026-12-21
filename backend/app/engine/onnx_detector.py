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


DEFAULT_CLASS_CONFIDENCE_THRESHOLDS: dict[str, float] = {
    "D00": 0.36,
    "D10": 0.34,
    "D20": 0.32,
    "D40": 0.25,
}
PARENT_DAMAGE_CLASSES: frozenset[str] = frozenset({"D20", "D40"})
CHILD_CRACK_CLASSES: frozenset[str] = frozenset({"D00", "D10"})


class Yolo26OnnxDetector(RoadDamageDetector):
    """Inference wrapper for YOLO26 exported with nms=False ([1, N, 6])."""

    def __init__(
        self,
        model_path: Path,
        confidence_threshold: float = 0.25,
        class_confidence_thresholds: dict[str, float] | None = None,
        nested_containment_threshold: float = 0.70,
        iou_threshold: float = 0.45,
        imgsz: int = 640,
        session: Any | None = None,
    ) -> None:
        self.model_path = Path(model_path)
        self.confidence_threshold = confidence_threshold
        self.class_confidence_thresholds = (
            dict(class_confidence_thresholds)
            if class_confidence_thresholds is not None
            else dict(DEFAULT_CLASS_CONFIDENCE_THRESHOLDS)
        )
        self.nested_containment_threshold = nested_containment_threshold
        self.iou_threshold = iou_threshold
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

    @staticmethod
    def _nms_indices(boxes: np.ndarray, scores: np.ndarray, iou_threshold: float) -> list[int]:
        """Pure-NumPy greedy NMS returning kept indices sorted by descending score."""
        if len(boxes) == 0:
            return []
        x1 = boxes[:, 0]
        y1 = boxes[:, 1]
        x2 = boxes[:, 2]
        y2 = boxes[:, 3]
        areas = np.maximum(0.0, x2 - x1) * np.maximum(0.0, y2 - y1)
        order = scores.argsort()[::-1]
        keep: list[int] = []
        while order.size > 0:
            i = int(order[0])
            keep.append(i)
            if order.size == 1:
                break
            rest = order[1:]
            xx1 = np.maximum(x1[i], x1[rest])
            yy1 = np.maximum(y1[i], y1[rest])
            xx2 = np.minimum(x2[i], x2[rest])
            yy2 = np.minimum(y2[i], y2[rest])
            inter = np.maximum(0.0, xx2 - xx1) * np.maximum(0.0, yy2 - yy1)
            union = areas[i] + areas[rest] - inter
            iou = np.where(union > 0.0, inter / union, 0.0)
            order = rest[iou <= iou_threshold]
        return keep

    def _decode_raw_head(self, preds: np.ndarray) -> np.ndarray:
        """Decode raw YOLO [4+nc, N] (cx, cy, w, h, cls_scores...) into [M, 6] via per-class NMS."""
        rows = preds.T  # [N, 4 + nc]
        class_scores = rows[:, 4:]
        cls_ids = np.argmax(class_scores, axis=1)
        confs = class_scores[np.arange(rows.shape[0]), cls_ids]

        mask = confs >= self.confidence_threshold
        if not np.any(mask):
            return np.empty((0, 6), dtype=np.float32)

        filtered = rows[mask]
        f_confs = confs[mask]
        f_cls = cls_ids[mask]

        cx, cy, w, h = filtered[:, 0], filtered[:, 1], filtered[:, 2], filtered[:, 3]
        xyxy = np.stack([cx - w / 2.0, cy - h / 2.0, cx + w / 2.0, cy + h / 2.0], axis=1)

        kept_rows: list[np.ndarray] = []
        for cls_id in np.unique(f_cls):
            cls_mask = f_cls == cls_id
            cls_boxes = xyxy[cls_mask]
            cls_scores = f_confs[cls_mask]
            for idx in self._nms_indices(cls_boxes, cls_scores, self.iou_threshold):
                bx1, by1, bx2, by2 = cls_boxes[idx]
                kept_rows.append(
                    np.array([bx1, by1, bx2, by2, cls_scores[idx], float(cls_id)], dtype=np.float32)
                )

        if not kept_rows:
            return np.empty((0, 6), dtype=np.float32)
        return np.stack(kept_rows, axis=0)

    def _threshold_for_class(self, damage_class: str) -> float:
        return max(
            self.confidence_threshold,
            float(self.class_confidence_thresholds.get(damage_class, self.confidence_threshold)),
        )

    @classmethod
    def _deduplicate_same_class(
        cls, detections: list[DetectionItem], iou_threshold: float
    ) -> list[DetectionItem]:
        """Apply per-class greedy NMS on normalized detection boxes."""
        if len(detections) <= 1:
            return detections
        kept: list[DetectionItem] = []
        classes = {d.damage_class for d in detections}
        for damage_class in sorted(classes):
            group = [d for d in detections if d.damage_class == damage_class]
            if len(group) == 1:
                kept.append(group[0])
                continue
            boxes = np.array([[d.x1, d.y1, d.x2, d.y2] for d in group], dtype=np.float32)
            scores = np.array([d.confidence for d in group], dtype=np.float32)
            for idx in cls._nms_indices(boxes, scores, iou_threshold):
                kept.append(group[idx])
        return kept

    @staticmethod
    def _suppress_nested_cracks(
        detections: list[DetectionItem], containment_threshold: float
    ) -> list[DetectionItem]:
        """Drop D00/D10 detections largely contained inside a D20/D40 detection."""
        if not detections or containment_threshold <= 0.0:
            return detections
        parents = [d for d in detections if d.damage_class in PARENT_DAMAGE_CLASSES]
        if not parents:
            return detections

        kept: list[DetectionItem] = []
        for det in detections:
            if det.damage_class not in CHILD_CRACK_CLASSES:
                kept.append(det)
                continue
            child_area = max(0.0, det.x2 - det.x1) * max(0.0, det.y2 - det.y1)
            if child_area <= 0.0:
                continue
            suppressed = False
            for parent in parents:
                if parent.confidence < det.confidence - 0.10:
                    continue
                ix1 = max(det.x1, parent.x1)
                iy1 = max(det.y1, parent.y1)
                ix2 = min(det.x2, parent.x2)
                iy2 = min(det.y2, parent.y2)
                inter_area = max(0.0, ix2 - ix1) * max(0.0, iy2 - iy1)
                if inter_area / child_area >= containment_threshold:
                    suppressed = True
                    break
            if not suppressed:
                kept.append(det)
        return kept

    def postprocess(
        self,
        raw_output: np.ndarray,
        orig_w: int,
        orig_h: int,
        scale: float,
        pad_x: float,
        pad_y: float,
    ) -> list[DetectionItem]:
        """Parse YOLO26 end-to-end [1, N, 6] or raw-head [1, 4+nc, N] outputs into normalized boxes."""
        preds = np.asarray(raw_output, dtype=np.float32)
        if preds.ndim == 3:
            preds = preds[0]
        if preds.size == 0:
            return []
        if preds.ndim != 2:
            raise ValueError(f"Unexpected YOLO26 ONNX output shape: {preds.shape}")

        num_classes = len(CLASS_INDEX_TO_CODE)
        if preds.shape[0] == 4 + num_classes and preds.shape[1] > preds.shape[0]:
            preds = self._decode_raw_head(preds)
            if preds.size == 0:
                return []
        elif preds.shape[1] < 6:
            raise ValueError(f"Unexpected YOLO26 ONNX output shape: {preds.shape}")

        # Detect whether box coordinates were emitted normalized to [0..1] or in pixels.
        coords = preds[:, :4]
        normalized_input = bool(np.all(np.abs(coords) <= 1.5))

        detections: list[DetectionItem] = []
        for row in preds:
            x1, y1, x2, y2, conf, cls_val = [float(v) for v in row[:6]]

            cls_idx = int(round(cls_val))
            if cls_idx < 0 or cls_idx >= len(CLASS_INDEX_TO_CODE):
                continue

            damage_class = CLASS_INDEX_TO_CODE[cls_idx]
            if conf < self._threshold_for_class(damage_class):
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
                    damage_class=damage_class,
                    confidence=round(min(1.0, max(0.0, conf)), 4),
                    x1=round(nx1, 4),
                    y1=round(ny1, 4),
                    x2=round(nx2, 4),
                    y2=round(ny2, 4),
                )
            )

        detections = self._deduplicate_same_class(detections, self.iou_threshold)
        detections = self._suppress_nested_cracks(
            detections, self.nested_containment_threshold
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
