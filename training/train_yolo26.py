"""Fast, lightweight YOLO26 training script tuned for RTX 5060 Ti (CUDA 13.2+)."""

from __future__ import annotations

import argparse
from pathlib import Path
import sys


def _preflight_cuda_check() -> str:
    import torch

    print(f"PyTorch: {torch.__version__} | CUDA build: {torch.version.cuda}")
    if not torch.cuda.is_available():
        print(
            "WARNING: CUDA is NOT available — training on CPU will be very slow.\n"
            "On RTX 5060 Ti (sm_120), install CUDA 13.2 wheels:\n"
            "  uv pip install torch torchvision --index-url https://download.pytorch.org/whl/cu132",
            file=sys.stderr,
        )
        return "cpu"

    name = torch.cuda.get_device_name(0)
    cap = torch.cuda.get_device_capability(0)
    vram_gb = torch.cuda.get_device_properties(0).total_memory / (1024**3)
    print(f"GPU: {name} | Compute capability: sm_{cap[0]}{cap[1]} | VRAM: {vram_gb:.1f} GB")
    return "0"


def main() -> None:
    parser = argparse.ArgumentParser(description="Train YOLO26 on prepared RDD2022 subset.")
    parser.add_argument(
        "--data",
        type=Path,
        default=Path("data/prepared/rdd2022_light.yaml"),
        help="Path to dataset YAML produced by prepare_dataset.py.",
    )
    parser.add_argument(
        "--model",
        type=str,
        default="yolo26n.pt",
        help="Pretrained YOLO26 checkpoint (default: yolo26n.pt; option: yolo26s.pt).",
    )
    parser.add_argument("--epochs", type=int, default=60, help="Training epochs (default: 60).")
    parser.add_argument("--imgsz", type=int, default=640, help="Image size (default: 640).")
    parser.add_argument(
        "--batch",
        type=int,
        default=-1,
        help="Batch size (-1 auto-fits VRAM, or set e.g. 16 / 32).",
    )
    parser.add_argument("--patience", type=int, default=15, help="Early stopping patience.")
    parser.add_argument("--workers", type=int, default=4, help="Dataloader workers.")
    parser.add_argument("--name", type=str, default="yolo26n_rdd_light", help="Run folder name.")
    parser.add_argument("--project", type=Path, default=Path("runs"), help="Output directory.")
    parser.add_argument(
        "--smoke",
        action="store_true",
        help="Quick 2-epoch sanity check on 10%% of the dataset before full training.",
    )
    parser.add_argument("--resume", action="store_true", help="Resume interrupted run from --model.")
    args = parser.parse_args()

    if not args.resume and not args.data.is_file():
        raise SystemExit(
            f"Dataset YAML not found: {args.data}\n"
            "Run prepare_dataset.py first."
        )

    device = _preflight_cuda_check()

    from ultralytics import YOLO

    model = YOLO(args.model)

    if args.resume:
        results = model.train(resume=True, device=device)
    else:
        epochs = 2 if args.smoke else args.epochs
        fraction = 0.1 if args.smoke else 1.0
        run_name = f"{args.name}_smoke" if args.smoke else args.name

        results = model.train(
            data=str(args.data.resolve()),
            epochs=epochs,
            fraction=fraction,
            imgsz=args.imgsz,
            batch=args.batch,
            patience=args.patience,
            device=device,
            workers=args.workers,
            amp=True,
            cache=False,  # keeps RAM & disk footprint minimal
            project=str(args.project.resolve()),
            name=run_name,
            exist_ok=True,
            # Road-friendly augmentations (avoid vertical flip since road horizon matters)
            fliplr=0.5,
            flipud=0.0,
            degrees=5.0,
            mosaic=0.8,
            close_mosaic=10,
            seed=42,
        )

    save_dir = Path(results.save_dir)
    best_pt = save_dir / "weights" / "best.pt"
    print("\n=== Training Finished ===")
    print(f"Run directory: {save_dir}")
    print(f"Best weights:  {best_pt}")
    if best_pt.is_file():
        print(
            "\nNext step — export ONNX & install into backend:\n"
            f"  python export_onnx.py --weights \"{best_pt}\" --install"
        )


if __name__ == "__main__":
    main()
