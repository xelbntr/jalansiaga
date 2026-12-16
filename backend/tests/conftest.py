"""Shared pytest fixtures using isolated temporary SQLite databases and uploads."""

from io import BytesIO
from pathlib import Path

from fastapi.testclient import TestClient
from PIL import Image
import pytest

from app.config import Settings
from app.main import create_app


def make_test_image_bytes(
    width: int = 320, height: int = 240, color: tuple[int, int, int] = (80, 84, 90)
) -> bytes:
    """Create an in-memory JPEG image payload for multipart upload tests."""
    img = Image.new("RGB", (width, height), color)
    buf = BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


@pytest.fixture()
def test_settings(tmp_path: Path) -> Settings:
    db_path = tmp_path / "test_jalansiaga.db"
    uploads_dir = tmp_path / "uploads"
    return Settings(
        engine_mode="mock",
        model_path=tmp_path / "models" / "missing.onnx",
        database_url=f"sqlite:///{db_path.as_posix()}",
        uploads_dir=uploads_dir,
        frontend_dist_dir=tmp_path / "nonexistent_dist",
        auto_seed=False,
    )


@pytest.fixture()
def client(test_settings: Settings):
    app = create_app(test_settings)
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture()
def seeded_client(tmp_path: Path):
    db_path = tmp_path / "seeded_jalansiaga.db"
    uploads_dir = tmp_path / "seeded_uploads"
    cfg = Settings(
        engine_mode="auto",
        model_path=tmp_path / "models" / "missing.onnx",
        database_url=f"sqlite:///{db_path.as_posix()}",
        uploads_dir=uploads_dir,
        frontend_dist_dir=tmp_path / "nonexistent_dist",
        auto_seed=True,
    )
    app = create_app(cfg)
    with TestClient(app) as test_client:
        yield test_client
