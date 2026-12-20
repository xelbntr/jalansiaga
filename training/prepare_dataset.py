"""Lightweight, zero-duplication RDD2022 dataset preparer for JalanSiaga YOLO26.

Supports two input layouts without copying images into train/val/test folders:
  1. Pre-formatted YOLO dataset (e.g., from Kaggle/HuggingFace/Roboflow) with data.yaml
  2. Raw RDD2022 country folders containing images/ and Pascal VOC annotations/xmls/

Strictly remaps classes to match backend/app/engine/base.py:
  0: D00  (Longitudinal Crack / Retak Memanjang)
  1: D10  (Transverse Crack / Retak Melintang)
  2: D20  (Alligator Crack / Retak Kulit Buaya)
  3: D40  (Pothole / Lubang Jalan)
"""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import random
import xml.etree.ElementTree as ET

from PIL import Image
import yaml

TARGET_CLASSES: tuple[str, ...] = ("D00", "D10", "D20", "D40")
CLASS_TO_ID: dict[str, int] = {name: idx for idx, name in enumerate(TARGET_CLASSES)}
IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".bmp", ".webp"}


def normalize_class_name(raw: str) -> str | None:
    """Map common RDD2022 label aliases to canonical D00/D10/D20/D40 codes."""
    text = raw.strip().upper()
    if text in CLASS_TO_ID:
        return text
    if "D00" in text or "LONGITUDINAL" in text:
        return "D00"
    if "D10" in text or "TRANSVERSE" in text:
        return "D10"
    if "D20" in text or "ALLIGATOR" in text:
        return "D20"
    if "D40" in text or "POTHOLE" in text:
        return "D40"
    return None


def _parse_yaml_names(names_field: object) -> dict[int, str]:
    if isinstance(names_field, list):
        return {i: str(v) for i, v in enumerate(names_field)}
    if isinstance(names_field, dict):
        return {int(k): str(v) for k, v in names_field.items()}
    return {}


def _find_label_for_image(image_path: Path) -> Path | None:
    """Locate the YOLO .txt label matching an image path."""
    parts = list(image_path.parts)
    for i in range(len(parts) - 1, -1, -1):
        if parts[i].lower() == "images":
            candidate = Path(*parts[:i], "labels", *parts[i + 1 :]).with_suffix(".txt")
            if candidate.is_file():
                return candidate
    sibling = image_path.with_suffix(".txt")
    if sibling.is_file():
        return sibling
    return None


def _find_xml_for_image(image_path: Path) -> Path | None:
    """Locate the Pascal VOC .xml annotation matching a raw RDD2022 image."""
    stem = image_path.stem
    parent = image_path.parent
    candidates = [
        parent.parent / "annotations" / "xmls" / f"{stem}.xml",
        parent.parent / "annotations" / f"{stem}.xml",
        parent / f"{stem}.xml",
    ]
    for path in candidates:
        if path.is_file():
            return path
    return None


def _resize_inplace(image_path: Path, max_side: int) -> None:
    """Downscale image in-place so its longest edge is <= max_side (saves disk & I/O)."""
    with Image.open(image_path) as img:
        w, h = img.size
        longest = max(w, h)
        if longest <= max_side:
            return
        scale = max_side / longest
        new_size = (max(1, int(round(w * scale))), max(1, int(round(h * scale))))
        rgb = img.convert("RGB").resize(new_size, Image.Resampling.BILINEAR)
        suffix = image_path.suffix.lower()
        if suffix in {".jpg", ".jpeg"}:
            rgb.save(image_path, quality=90, optimize=True)
        else:
            rgb.save(image_path)


def _convert_voc_xml_to_yolo(xml_path: Path, out_txt: Path) -> list[int]:
    """Convert one Pascal VOC XML file to YOLO normalized format. Returns kept class IDs."""
    tree = ET.parse(xml_path)
    root = tree.getroot()
    size_el = root.find("size")
    if size_el is None:
        out_txt.parent.mkdir(parents=True, exist_ok=True)
        out_txt.write_text("", encoding="utf-8")
        return []

    img_w = float(size_el.findtext("width", "0"))
    img_h = float(size_el.findtext("height", "0"))
    if img_w <= 0 or img_h <= 0:
        return []

    lines: list[str] = []
    class_ids: list[int] = []
    for obj in root.findall("object"):
        raw_name = obj.findtext("name", "")
        code = normalize_class_name(raw_name)
        if code is None:
            continue
        bbox = obj.find("bndbox")
        if bbox is None:
            continue
        xmin = max(0.0, min(img_w, float(bbox.findtext("xmin", "0"))))
        ymin = max(0.0, min(img_h, float(bbox.findtext("ymin", "0"))))
        xmax = max(0.0, min(img_w, float(bbox.findtext("xmax", "0"))))
        ymax = max(0.0, min(img_h, float(bbox.findtext("ymax", "0"))))
        bw = xmax - xmin
        bh = ymax - ymin
        if bw <= 1.0 or bh <= 1.0:
            continue
        cx = (xmin + xmax) / 2.0 / img_w
        cy = (ymin + ymax) / 2.0 / img_h
        nw = bw / img_w
        nh = bh / img_h
        cid = CLASS_TO_ID[code]
        class_ids.append(cid)
        lines.append(f"{cid} {cx:.6f} {cy:.6f} {nw:.6f} {nh:.6f}")

    out_txt.parent.mkdir(parents=True, exist_ok=True)
    out_txt.write_text("\n".join(lines), encoding="utf-8")
    return class_ids


def _remap_yolo_label_inplace(label_path: Path, src_id_map: dict[int, int]) -> list[int]:
    """Rewrite a YOLO label file using src_id_map, dropping unmapped classes."""
    text = label_path.read_text(encoding="utf-8").strip()
    if not text:
        return []

    new_lines: list[str] = []
    class_ids: list[int] = []
    changed = False
    for line in text.splitlines():
        parts = line.strip().split()
        if len(parts) < 5:
            changed = True
            continue
        try:
            old_id = int(float(parts[0]))
        except ValueError:
            changed = True
            continue
        if old_id not in src_id_map:
            changed = True
            continue
        new_id = src_id_map[old_id]
        if new_id != old_id:
            changed = True
        class_ids.append(new_id)
        new_lines.append(" ".join([str(new_id), *parts[1:5]]))

    if changed:
        label_path.write_text("\n".join(new_lines), encoding="utf-8")
    return class_ids


def _build_src_id_map(data_yaml: Path | None) -> dict[int, int]:
    """Determine source class_id -> target class_id (0..3) mapping."""
    if data_yaml and data_yaml.is_file():
        cfg = yaml.safe_load(data_yaml.read_text(encoding="utf-8")) or {}
        names = _parse_yaml_names(cfg.get("names"))
        if names:
            mapping: dict[int, int] = {}
            for src_id, raw_name in names.items():
                code = normalize_class_name(raw_name)
                if code is not None:
                    mapping[src_id] = CLASS_TO_ID[code]
            if mapping:
                return mapping
    # Default identity mapping if no data.yaml names are present
    return {0: 0, 1: 1, 2: 2, 3: 3}


def _scan_images(root: Path, exclude_dirs: set[str]) -> list[Path]:
    images: list[Path] = []
    for path in root.rglob("*"):
        if not path.is_file() or path.suffix.lower() not in IMAGE_EXTS:
            continue
        if any(part.lower() in exclude_dirs for part in path.parts):
            continue
        images.append(path.resolve())
    images.sort()
    return images


def _split_and_cap(
    positives: list[Path],
    negatives: list[Path],
    max_images: int,
    background_ratio: float,
    val_ratio: float,
    test_ratio: float,
    seed: int,
) -> tuple[list[Path], list[Path], list[Path]]:
    rng = random.Random(seed)
    rng.shuffle(positives)
    rng.shuffle(negatives)

    if max_images > 0 and (len(positives) + len(negatives)) > max_images:
        target_bg = min(len(negatives), int(round(max_images * background_ratio)))
        target_pos = min(len(positives), max_images - target_bg)
        selected = positives[:target_pos] + negatives[:target_bg]
    else:
        max_bg = int(round(len(positives) * background_ratio / max(0.05, 1.0 - background_ratio)))
        selected = positives + negatives[: min(len(negatives), max_bg)]

    rng.shuffle(selected)
    total = len(selected)
    n_test = int(round(total * test_ratio))
    n_val = int(round(total * val_ratio))
    test_list = selected[:n_test]
    val_list = selected[n_test : n_test + n_val]
    train_list = selected[n_test + n_val :]
    return train_list, val_list, test_list


def _write_list(path: Path, items: list[Path]) -> None:
    path.write_text("\n".join(str(p).replace("\\", "/") for p in items) + "\n", encoding="utf-8")


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Prepare a lightweight, zero-copy RDD2022 YOLO dataset for JalanSiaga."
    )
    parser.add_argument(
        "--source",
        type=Path,
        required=True,
        help="Path to extracted RDD2022 dataset folder (YOLO or raw VOC XML layout).",
    )
    parser.add_argument(
        "--out",
        type=Path,
        default=Path("data/prepared"),
        help="Output folder for train/val/test .txt lists and rdd2022_light.yaml.",
    )
    parser.add_argument(
        "--format",
        choices=("auto", "yolo", "voc"),
        default="auto",
        help="Source annotation format (default: auto-detect).",
    )
    parser.add_argument(
        "--max-images",
        type=int,
        default=12000,
        help="Cap total images to keep training fast (0 = use all). Default: 12000.",
    )
    parser.add_argument(
        "--background-ratio",
        type=float,
        default=0.10,
        help="Max fraction of negative (no-damage) images to keep. Default: 0.10.",
    )
    parser.add_argument(
        "--resize-inplace",
        type=int,
        default=0,
        help="If >0 (e.g., 640), downscale images in-place so max(w, h) <= this value.",
    )
    parser.add_argument(
        "--skip-countries",
        nargs="*",
        default=["Norway", "China_Drone"],
        help="Folder names to exclude (default: Norway China_Drone).",
    )
    parser.add_argument("--val-ratio", type=float, default=0.15)
    parser.add_argument("--test-ratio", type=float, default=0.05)
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    source = args.source.resolve()
    if not source.is_dir():
        raise SystemExit(f"Source directory not found: {source}")

    out_dir = args.out.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)

    exclude_dirs = {name.lower() for name in args.skip_countries}
    data_yaml = source / "data.yaml"
    if not data_yaml.is_file():
        yamls = list(source.glob("*.yaml")) + list(source.glob("*.yml"))
        data_yaml = yamls[0] if yamls else None

    fmt = args.format
    if fmt == "auto":
        if any(source.rglob("*.xml")):
            fmt = "voc"
        else:
            fmt = "yolo"

    print(f"Source: {source}")
    print(f"Detected format: {fmt}")
    if exclude_dirs:
        print(f"Skipping folders matching: {sorted(exclude_dirs)}")

    images = _scan_images(source, exclude_dirs)
    print(f"Found {len(images)} candidate images.")
    if not images:
        raise SystemExit("No images found in source directory.")

    src_id_map = _build_src_id_map(data_yaml) if fmt == "yolo" else {}
    if fmt == "yolo":
        print(f"Class ID remap (source -> JalanSiaga 0..3): {src_id_map}")

    positives: list[Path] = []
    negatives: list[Path] = []
    class_counts: Counter[int] = Counter()
    missing_ann = 0

    for img_path in images:
        if fmt == "voc":
            xml_path = _find_xml_for_image(img_path)
            if xml_path is None:
                missing_ann += 1
                continue
            label_path = (
                img_path.parent.parent / "labels" / f"{img_path.stem}.txt"
                if img_path.parent.name.lower() == "images"
                else img_path.with_suffix(".txt")
            )
            cids = _convert_voc_xml_to_yolo(xml_path, label_path)
        else:
            label_path = _find_label_for_image(img_path)
            if label_path is None:
                missing_ann += 1
                continue
            cids = _remap_yolo_label_inplace(label_path, src_id_map)

        if cids:
            positives.append(img_path)
            class_counts.update(cids)
        else:
            negatives.append(img_path)

    print(
        f"Annotated: {len(positives)} positive, {len(negatives)} negative, "
        f"{missing_ann} skipped (no annotation)."
    )
    if not positives:
        raise SystemExit("No positive D00/D10/D20/D40 annotations found. Check dataset layout.")

    train_list, val_list, test_list = _split_and_cap(
        positives=positives,
        negatives=negatives,
        max_images=args.max_images,
        background_ratio=args.background_ratio,
        val_ratio=args.val_ratio,
        test_ratio=args.test_ratio,
        seed=args.seed,
    )

    selected = train_list + val_list + test_list
    if args.resize_inplace > 0:
        print(f"Resizing {len(selected)} selected images in-place (max side {args.resize_inplace}px)...")
        for idx, img_path in enumerate(selected, start=1):
            _resize_inplace(img_path, args.resize_inplace)
            if idx % 2000 == 0:
                print(f"  resized {idx}/{len(selected)}")

    train_txt = out_dir / "train.txt"
    val_txt = out_dir / "val.txt"
    test_txt = out_dir / "test.txt"
    _write_list(train_txt, train_list)
    _write_list(val_txt, val_list)
    _write_list(test_txt, test_list)

    yaml_path = out_dir / "rdd2022_light.yaml"
    dataset_cfg = {
        "path": str(out_dir).replace("\\", "/"),
        "train": "train.txt",
        "val": "val.txt",
        "test": "test.txt",
        "names": {i: name for i, name in enumerate(TARGET_CLASSES)},
    }
    yaml_path.write_text(yaml.safe_dump(dataset_cfg, sort_keys=False), encoding="utf-8")

    print("\n=== Summary ===")
    print(f"Splits: train={len(train_list)}, val={len(val_list)}, test={len(test_list)}")
    print("Total box counts (before capping):")
    for idx, code in enumerate(TARGET_CLASSES):
        print(f"  {idx} ({code}): {class_counts[idx]}")
    print(f"Wrote dataset config: {yaml_path}")
    print("Zero images were copied — train/val/test reference original files directly.")


if __name__ == "__main__":
    main()
