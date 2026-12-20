"""Export trained YOLO26 .pt weights to ONNX and verify compatibility with JalanSiaga."""

from __future__ import annotations

import argparse
from pathlib import Path
import shutil
import time

import numpy as np
import onnxruntime as ort


def verify_onnx(onnx_path: Path, imgsz: int, runs: int = 5) -> None:
    """Verify CPU ONNX Runtime loading, output shape contract, and rough latency."""
    session = ort.InferenceSession(str(onnx_path), providers=["CPUExecutionProvider"])
    inp = session.get_inputs()[0]
    out = session.get_outputs()[0]
    print(f"ONNX input : name={inp.name}, shape={inp.shape}, type={inp.type}")
    print(f"ONNX output: name={out.name}, shape={out.shape}, type={out.type}")

    dummy = np.random.rand(1, 3, imgsz, imgsz).astype(np.float32)
    # Warm-up
    sample_out = session.run(None, {inp.name: dummy})[0]
    arr = np.asarray(sample_out)
    print(f"Runtime output tensor shape: {arr.shape}")

    if not (
        (arr.ndim == 3 and arr.shape[2] >= 6)
        or (arr.ndim == 2 and arr.shape[1] >= 6)
    ):
        raise SystemExit(
            f"ERROR: Unexpected output shape {arr.shape}. "
            "JalanSiaga Yolo26OnnxDetector expects end-to-end [1, N, 6] or [N, 6] "
            "([x1, y1, x2, y2, conf, cls_id])."
        )

    times_ms: list[float] = []
    for _ in range(runs):
        t0 = time.perf_counter()
        session.run(None, {inp.name: dummy})
        times_ms.append((time.perf_counter() - t0) * 1000.0)

    avg_ms = sum(times_ms) / len(times_ms)
    size_mb = onnx_path.stat().st_size / (1024 * 1024)
    print(f"File size: {size_mb:.2f} MB | Avg CPU inference ({runs} runs): {avg_ms:.1f} ms/image")
    print("OK: Output contract matches backend/app/engine/onnx_detector.py")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Export YOLO26 .pt checkpoint to CPU-ready ONNX for JalanSiaga."
    )
    parser.add_argument(
        "--weights",
        type=Path,
        required=True,
        help="Path to trained best.pt checkpoint.",
    )
    parser.add_argument("--imgsz", type=int, default=640, help="Export input size (default: 640).")
    parser.add_argument("--opset", type=int, default=17, help="ONNX opset version (default: 17).")
    parser.add_argument(
        "--install",
        action="store_true",
        help="Copy the exported ONNX file to ../backend/models/yolo26.onnx.",
    )
    parser.add_argument(
        "--dest",
        type=Path,
        default=Path("../backend/models/yolo26.onnx"),
        help="Destination path when --install is set.",
    )
    args = parser.parse_args()

    weights = args.weights.resolve()
    if not weights.is_file():
        raise SystemExit(f"Weights file not found: {weights}")

    from ultralytics import YOLO

    model = YOLO(str(weights))
    # YOLO26 exports its native end-to-end NMS-free [1, 300, 6] head by default.
    exported = model.export(
        format="onnx",
        imgsz=args.imgsz,
        opset=args.opset,
        simplify=True,
        dynamic=False,
    )
    onnx_path = Path(exported).resolve()
    print(f"\nExported ONNX: {onnx_path}")

    verify_onnx(onnx_path, imgsz=args.imgsz)

    if args.install:
        dest = args.dest.resolve()
        dest.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(onnx_path, dest)
        print(f"\nInstalled to: {dest}")
        print(
            "Now start the backend (ENGINE_MODE=auto or ENGINE_MODE=onnx) "
            "and check GET /api/health to confirm active_engine is 'yolo26-onnx'."
        )


if __name__ == "__main__":
    main()
