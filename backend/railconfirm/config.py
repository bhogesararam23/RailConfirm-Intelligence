"""Application configuration for RailConfirm Intelligence.

All configuration is sourced from environment variables or defaults.
No secrets are hardcoded. No external network calls are made at startup.
"""

from __future__ import annotations

from pathlib import Path

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

# Anchored to the repository layout so that artifact and dataset paths resolve
# identically whether the process starts from the repository root or from
# backend/. A relative path that depends on the current working directory makes
# "which artifact was loaded" unreproducible.
BACKEND_ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = BACKEND_ROOT.parent


def anchor_path(path: Path) -> Path:
    """Resolve a configured directory relative to the repository root."""
    return path if path.is_absolute() else (REPO_ROOT / path).resolve()


class Settings(BaseSettings):
    """Application settings loaded from environment variables.

    All settings have safe defaults so the application can start without
    any environment configuration (local-first development mode).
    """

    model_config = SettingsConfigDict(
        env_prefix="RAILCONFIRM_",
        env_file=REPO_ROOT / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
    )

    # ── Application ────────────────────────────────────────────────────────────
    app_name: str = "RailConfirm Intelligence API"
    app_version: str = "0.1.0"
    debug: bool = False

    # Root log level. Access logs carry request metadata only — never request
    # bodies, statuses or identifiers.
    log_level: str = "INFO"

    # ── Server ─────────────────────────────────────────────────────────────────
    host: str = "127.0.0.1"
    port: int = 8000

    # Origins permitted to call the API from a browser. The development frontend
    # is served on localhost:3000; nothing else is trusted unless configured, so
    # a stray third-party page cannot read predictions from a user's session.
    cors_allowed_origins: list[str] = [
        "http://localhost:3000",
        "http://127.0.0.1:3000",
    ]

    # Largest request body accepted, in bytes. Bounds memory use before parsing.
    max_request_bytes: int = 65_536

    # ── Paths ──────────────────────────────────────────────────────────────────
    # Approved local research datasets. This is a Git-ignored path: passing a
    # technical validation is not permission to publish the file.
    data_dir: Path = Path("data/processed")

    # Directory where model artifacts are stored (also Git-ignored by default).
    models_dir: Path = Path("models")

    # Where the opt-in prediction history lives.
    storage_dir: Path = Path("data/storage")

    # ── Prediction history ─────────────────────────────────────────────────────
    # Storing a report needs this switch *and* the caller's `persist` flag. A local
    # tool that quietly accumulated ticket data would contradict its own privacy
    # claim, so the default writes nothing at all.
    persist_predictions: bool = False

    # How long a stored report survives before a purge may remove it.
    prediction_retention_days: int = 30

    # ── Outcome journal (ADR-0054) ─────────────────────────────────────────────
    # Lets a person track a booking and record what its chart said. Loopback only.
    outcome_journal: bool = False

    # Days after the journey date that a tracked booking is kept. The floor leaves time
    # for the outcome and for collection; without one, consented bookings would expire
    # before anyone could review them.
    journal_retention_days: int = 60

    # Who reviewed and adopted the participant consent notice, which is a draft until
    # someone does. While this is unset no booking can be offered to research at all.
    consent_notice_reviewed_by: str | None = None

    # ── Operator workbench (ADR-0050) ──────────────────────────────────────────
    # Local operator tools are disabled by default. Enabling requires local-only
    # access (127.0.0.1 / ::1) and an explicit operator directory.
    operator_enabled: bool = False
    operator_dir: Path = Path("data/operator")

    # ── Inference ──────────────────────────────────────────────────────────────
    # Minimum sample threshold below which the baseline abstains.
    min_sample_threshold: int = 30

    # Upper bound on a model artifact read, so a corrupt or oversized file cannot
    # exhaust memory before it is validated.
    max_artifact_bytes: int = 4_194_304

    # ── Model registry ─────────────────────────────────────────────────────────
    # Active model version identifier. "no_model_v0" means no artifact is promoted.
    active_model_version: str = "no_model_v0"

    # An artifact answers one target only, so the second target needs its own name.
    # Unset means "use active_model_version", whose declared target then decides.
    active_model_version_cnf_or_rac: str | None = None

    # ── Demonstration mode (ADR-0053) ──────────────────────────────────────────
    # Lets the registry serve an artifact fitted on generated rows, labelled as a
    # demonstration everywhere it appears. While it is on, real artifacts are refused:
    # one server never mixes demonstration figures with estimates.
    demo_mode: bool = False

    # ── Data ───────────────────────────────────────────────────────────────────
    # Version tag for the currently loaded dataset.
    data_version: str = "none"

    @field_validator("data_dir", "models_dir", "storage_dir", "operator_dir", mode="after")
    @classmethod
    def _anchor_directories(cls, value: Path) -> Path:
        return anchor_path(value)

    @field_validator(
        "active_model_version_cnf_or_rac", "consent_notice_reviewed_by", mode="before"
    )
    @classmethod
    def _blank_means_unset(cls, value: object) -> object:
        """``NAME=`` in an env file arrives as an empty string, not as unset."""
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @field_validator("prediction_retention_days", mode="after")
    @classmethod
    def _require_retention_floor(cls, value: int) -> int:
        if value < 1:
            raise ValueError(
                "RAILCONFIRM_PREDICTION_RETENTION_DAYS must be at least 1: history "
                "without a retention floor is an accumulation of ticket data."
            )
        return value

    @field_validator("journal_retention_days", mode="after")
    @classmethod
    def _require_journal_window(cls, value: int) -> int:
        if not 14 <= value <= 365:
            raise ValueError(
                "RAILCONFIRM_JOURNAL_RETENTION_DAYS must be between 14 and 365: a missing "
                "outcome is only settled a week after the journey, and a journal without an "
                "end date is an accumulation of ticket data."
            )
        return value

    @field_validator("log_level", mode="after")
    @classmethod
    def _validate_log_level(cls, value: str) -> str:
        level = value.strip().upper()
        if level not in {"CRITICAL", "ERROR", "WARNING", "INFO", "DEBUG"}:
            raise ValueError(
                f"RAILCONFIRM_LOG_LEVEL must be one of CRITICAL, ERROR, WARNING, "
                f"INFO, DEBUG; got {value!r}."
            )
        return level

    @field_validator("max_artifact_bytes", "max_request_bytes", mode="after")
    @classmethod
    def _require_positive_limit(cls, value: int) -> int:
        if value < 1:
            raise ValueError("byte limits must be at least 1.")
        return value

    @field_validator("cors_allowed_origins", mode="after")
    @classmethod
    def _reject_wildcard_origin(cls, value: list[str]) -> list[str]:
        # "*" combined with credentials is the classic CORS misconfiguration, and
        # an unbounded origin list makes the local-first privacy claim false.
        if any(origin.strip() in ("", "*") for origin in value):
            raise ValueError(
                "RAILCONFIRM_CORS_ALLOWED_ORIGINS must list explicit origins; "
                "'*' and empty entries are not accepted."
            )
        return [origin.strip().rstrip("/") for origin in value]


# Singleton instance — import this throughout the application.
settings = Settings()
