"""GET /v1/health endpoint."""

from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, Request

from railconfirm.api.dependencies import get_engine, get_prediction_store
from railconfirm.api.v1.schemas import MAX_PASSENGERS_PER_REQUEST, HealthResponse
from railconfirm.config import settings
from railconfirm.domain.prediction import PredictionTarget
from railconfirm.inference.engine import InferenceEngine
from railconfirm.storage.predictions import PredictionStore

router = APIRouter()


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Health and model availability check",
    description=(
        "Reports the configured version identifiers and whether a validated, "
        "promoted model artifact could serve a prediction right now. "
        "`model_version: no_model_v0` with `model_available: false` is the "
        "expected state of the local-first build."
    ),
    tags=["health"],
)
async def health_check(
    request: Request,
    engine: Annotated[InferenceEngine, Depends(get_engine)],
    store: Annotated[PredictionStore | None, Depends(get_prediction_store)],
) -> HealthResponse:
    """Return API health plus the registry state an operator needs to triage."""
    resolution = engine.registry.resolve(PredictionTarget.FINAL_CHART_CNF)
    validated = resolution.is_ready
    served = (validated or resolution.is_demonstration) and resolution.artifact is not None
    # Report the threshold that actually governs the next prediction: a promoted
    # artifact carries its own, and the fallback baseline's would be misleading.
    active_threshold = (
        resolution.artifact.metadata.min_sample_threshold
        if served and resolution.artifact is not None
        else engine.baseline.min_sample_threshold
    )
    history: dict[str, bool | int | str] = {}
    if store is not None:
        history = {
            "enabled": True,
            "retention_days": store.retention_days,
            "stored_reports": store.size,
        }
    journal = request.app.state.journal
    return HealthResponse(
        status="ok",
        model_version=resolution.version if served else "no_model_v0",
        data_version=settings.data_version,
        app_version=settings.app_version,
        model_available=validated,
        demonstration_mode=engine.registry.demo_mode,
        registry_status=resolution.status.value,
        limits={
            "max_passengers_per_request": MAX_PASSENGERS_PER_REQUEST,
            "min_sample_threshold": active_threshold,
            "max_artifact_bytes": settings.max_artifact_bytes,
            "max_request_bytes": settings.max_request_bytes,
        },
        prediction_history=history,
        outcome_journal=(
            {}
            if journal is None
            else {"enabled": True, "retention_days": journal.retention_days}
        ),
    )
