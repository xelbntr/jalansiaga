"""Application configuration loaded from environment variables."""

from pathlib import Path
from typing import Literal

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    """Runtime settings for the JalanSiaga FastAPI backend."""

    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    engine_mode: Literal["mock", "onnx", "auto"] = "auto"
    model_path: Path = BASE_DIR / "models" / "yolo26.onnx"
    confidence_threshold: float = 0.25
    class_confidence_thresholds: dict[str, float] = {
        "D00": 0.36,
        "D10": 0.34,
        "D20": 0.32,
        "D40": 0.25,
    }
    nested_crack_containment_threshold: float = 0.70
    database_url: str = f"sqlite:///{(BASE_DIR / 'jalansiaga.db').as_posix()}"
    uploads_dir: Path = BASE_DIR / "uploads"
    frontend_dist_dir: Path = BASE_DIR.parent / "frontend" / "dist"
    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:8000",
        "http://127.0.0.1:8000",
    ]
    auto_seed: bool = True
    max_upload_mb: int = 10

    @field_validator("model_path", "uploads_dir", "frontend_dist_dir", mode="before")
    @classmethod
    def _resolve_relative_path(cls, value: str | Path) -> Path:
        path = Path(value)
        if not path.is_absolute():
            return (BASE_DIR / path).resolve()
        return path
