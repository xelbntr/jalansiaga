"""Image upload validation, EXIF normalization, and local disk storage."""

from io import BytesIO
from pathlib import Path
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from PIL import Image, ImageOps, UnidentifiedImageError


async def read_and_validate_image(
    upload: UploadFile, max_upload_mb: int = 10
) -> tuple[Image.Image, bytes]:
    """Read an UploadFile, enforce size limits, and decode via Pillow with EXIF transpose."""
    raw_bytes = await upload.read()
    max_bytes = max_upload_mb * 1024 * 1024
    if not raw_bytes:
        raise HTTPException(status_code=400, detail="File gambar kosong.")
    if len(raw_bytes) > max_bytes:
        raise HTTPException(
            status_code=413,
            detail=f"Ukuran gambar melebihi batas {max_upload_mb} MB.",
        )

    try:
        with Image.open(BytesIO(raw_bytes)) as img:
            normalized = ImageOps.exif_transpose(img).convert("RGB")
            normalized.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise HTTPException(
            status_code=400,
            detail="File yang diunggah bukan gambar yang valid.",
        ) from exc

    return normalized, raw_bytes


def save_image_to_uploads(
    image: Image.Image, uploads_dir: Path, subdir: str
) -> tuple[str, int, int]:
    """Persist an RGB Pillow image as JPEG under uploads/<subdir>/ and return relative POSIX path."""
    target_dir = uploads_dir / subdir
    target_dir.mkdir(parents=True, exist_ok=True)
    filename = f"{uuid4().hex}.jpg"
    target_path = target_dir / filename
    image.save(target_path, format="JPEG", quality=88, optimize=True)
    width, height = image.size
    rel_path = (Path(subdir) / filename).as_posix()
    return rel_path, width, height
