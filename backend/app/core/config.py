"""Typed application settings, loaded from environment / .env."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parents[2]
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BACKEND_DIR / ".env",
        env_prefix="QIS_",
        extra="ignore",
        case_sensitive=False,
    )

    # --- identity ---
    APP_NAME: str = "QIS - AI Dynamic Quality Inspection System"
    APP_VERSION: str = "1.0.0"
    ENV: str = "development"
    API_V1_PREFIX: str = "/api/v1"
    LOG_LEVEL: str = "INFO"

    # --- server ---
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    CORS_ORIGINS: list[str] = Field(
        default_factory=lambda: [
            "http://localhost:5173",
            "http://127.0.0.1:5173",
            "http://localhost:3000",
        ]
    )

    # --- persistence ---
    DATABASE_URL: str = f"sqlite:///{BACKEND_DIR / 'qis.db'}"
    SQL_ECHO: bool = False

    # --- dataset selection ---
    # "synthetic" = the generated 12-machine plant.
    # "ai4i"      = the real UCI AI4I 2020 milling-machine benchmark.
    # Switching this repoints the model artifacts, the seed data and the
    # simulator in one move; nothing else in the codebase knows the difference.
    DATASET: str = "synthetic"

    # --- paths ---
    PROJECT_ROOT: Path = PROJECT_ROOT
    ML_DIR: Path = PROJECT_ROOT / "ml"
    DATA_DIR: Path = PROJECT_ROOT / "data"

    # --- simulator ---
    SIMULATOR_ENABLED: bool = True
    SIMULATOR_INTERVAL_SECONDS: float = 2.0
    SIMULATOR_PARTS_PER_TICK: int = 2

    # --- alerting ---
    ALERT_RISK_THRESHOLD: float = 0.75
    ALERT_CONSECUTIVE_FAILS: int = 3

    # --- retention ---
    MAX_LIVE_BUFFER: int = 400

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _split_origins(cls, v):
        if isinstance(v, str) and not v.strip().startswith("["):
            return [o.strip() for o in v.split(",") if o.strip()]
        return v

    @property
    def is_dev(self) -> bool:
        return self.ENV.lower() in {"dev", "development", "local"}

    @property
    def is_ai4i(self) -> bool:
        return self.DATASET.lower() == "ai4i"

    @property
    def ARTIFACTS_DIR(self) -> Path:
        base = self.PROJECT_ROOT / "ml" / "artifacts"
        return base / "ai4i" if self.is_ai4i else base

    @property
    def dataset_label(self) -> str:
        return (
            "AI4I 2020 Predictive Maintenance (UCI 601)"
            if self.is_ai4i
            else "Synthetic 12-machine plant"
        )

    @property
    def model_path(self) -> Path:
        return self.ARTIFACTS_DIR / "model.json"

    @property
    def model_meta_path(self) -> Path:
        return self.ARTIFACTS_DIR / "model_meta.json"

    @property
    def metrics_path(self) -> Path:
        return self.ARTIFACTS_DIR / "metrics.json"

    @property
    def importance_path(self) -> Path:
        return self.ARTIFACTS_DIR / "feature_importance.json"

    @property
    def eda_path(self) -> Path:
        return self.DATA_DIR / "eda_report.json"

    @property
    def dataset_path(self) -> Path:
        if self.is_ai4i:
            return self.DATA_DIR / "ai4i_canonical.csv"
        return self.DATA_DIR / "manufacturing_dataset.csv"

    @property
    def sample_path(self) -> Path:
        if self.is_ai4i:
            return self.DATA_DIR / "ai4i_canonical.csv"
        return self.DATA_DIR / "manufacturing_sample.csv"


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
