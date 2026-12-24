"""Inference engine for RailConfirm Intelligence.

Coordinates model resolution, feature snapshot building, passenger-level
inference, group outcome calculation, and abstention reporting.

In the current build (Phase 0–7, local-first), no artifact is promoted and no
dataset is approved, so the engine abstains with the specific gate that is closed:
``no_trained_model``, ``model_artifact_invalid`` or ``no_approved_data``. The one
exception is a server explicitly started in demonstration mode, whose answers are
computed from generated rows and labelled that way throughout (ADR-0053).
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping, Sequence
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any

from railconfirm.domain.journey import Journey
from railconfirm.domain.passenger import StatusObservation
from railconfirm.domain.prediction import (
    FEATURE_SCHEMA_VERSION,
    AbstentionReason,
    PassengerOutcome,
    PredictionRecord,
    PredictionTarget,
    make_abstention_outcome,
)
from railconfirm.domain.status import NormalizedStatus
from railconfirm.domain.validation import validate_prediction_timing
from railconfirm.inference.baseline import (
    HistoricalFrequencyBaseline,
)
from railconfirm.inference.calibration import CalibrationSpec, calibrate_outcome
from railconfirm.inference.group import compute_group_outcomes
from railconfirm.inference.registry import ModelRegistry

DEMONSTRATION_NOTICE = (
    "SYNTHETIC DEMONSTRATION: this figure was computed from computer-generated bookings, "
    "not railway records. It shows how the software works and says nothing about whether "
    "a real ticket will be confirmed. Do not use it to make a travel decision."
)
"""Carried first in ``limitations`` and as its own response field (ADR-0053)."""


class InferenceEngine:
    """Core inference coordinator for manual and future batch predictions."""

    def __init__(
        self,
        registry: ModelRegistry | None = None,
        baseline: HistoricalFrequencyBaseline | None = None,
    ) -> None:
        self.registry = registry or ModelRegistry()
        self.baseline = baseline or HistoricalFrequencyBaseline()

    def predict(
        self,
        journey: Journey,
        passenger_inputs: Sequence[Mapping[str, Any]],
        prediction_at: datetime,
        target: PredictionTarget = PredictionTarget.FINAL_CHART_CNF,
    ) -> PredictionRecord:
        """Run prediction pipeline for a journey and set of passenger inputs.

        Parameters
        ----------
        journey:
            Journey context.
        passenger_inputs:
            List of dicts containing 'passenger_id', 'original_obs', 'current_obs'.
        prediction_at:
            Offset-aware effective timestamp of the prediction request. Required:
            an estimate with no as-of time cannot say which evidence it used.
        target:
            PredictionTarget, default FINAL_CHART_CNF.

        Raises
        ------
        TemporalIntegrityError
            If the prediction timestamp is naive, is on or after the journey date,
            or precedes evidence supplied with the request.

        Returns
        -------
        PredictionRecord
            Immutable result containing per-passenger outcomes and group outcome.
        """
        now = datetime.now(UTC)
        effective_prediction_at = prediction_at

        validate_prediction_timing(
            journey_date=journey.journey_date,
            prediction_at=effective_prediction_at,
            observation_times=[
                (str(p_inp["passenger_id"]), p_inp["current_obs"].observed_at)
                for p_inp in passenger_inputs
            ],
        )

        # Resolve what may legitimately serve this request. A configured-but-broken
        # artifact is reported as such instead of masquerading as "no model yet".
        estimator, resolution = self.registry.estimator(target, self.baseline)
        artifact = resolution.artifact
        is_demonstration = resolution.is_demonstration
        is_model_served = resolution.is_ready or is_demonstration
        calibration: CalibrationSpec | None = None

        if is_model_served and artifact is not None:
            model_version = artifact.metadata.version
            feature_schema_version = artifact.metadata.feature_schema_version
            limitations = list(artifact.metadata.limitations)
            if is_demonstration:
                limitations.insert(0, DEMONSTRATION_NOTICE)
            calibration = artifact.metadata.calibration
            if calibration is None:
                limitations.append(
                    "Probabilities are not calibrated; no validation of predicted "
                    "against observed outcome frequency has been recorded."
                )
            else:
                limitations.append(
                    f"Probabilities are calibrated — {calibration.description}. The "
                    "correction is fitted to the target event, so the split between the "
                    "classes inside that event keeps the model's own proportions and is "
                    "not separately calibrated."
                )
        else:
            model_version = "no_model_v0"
            # The schema this build derives, not the one an older record happened to carry.
            # A literal here was a second copy of a versioned constant, and it had already
            # drifted two majors from the build that wrote it.
            feature_schema_version = FEATURE_SCHEMA_VERSION
            limitations = [
                "RailConfirm is an independent research tool and not an official IRCTC service.",
                "Predictions represent probabilities of reservation outcomes, not guaranteed confirmations.",
                (
                    "No promoted model artifact is active for this target. "
                    f"Registry state: {resolution.status.value} — {resolution.detail}"
                ),
            ]

        passenger_outcomes: list[PassengerOutcome] = []
        warnings: list[str] = []

        for p_inp in passenger_inputs:
            p_id = p_inp["passenger_id"]
            curr_obs: StatusObservation = p_inp["current_obs"]
            parsed = curr_obs.parsed

            # Unknown status takes precedence in abstention
            if parsed.normalized == NormalizedStatus.UNKNOWN:
                outcome = make_abstention_outcome(
                    passenger_id=p_id,
                    reason=AbstentionReason.UNKNOWN_STATUS,
                )
                warnings.append(
                    f"Passenger {p_id[:8]}: Status '{curr_obs.raw_status}' could not be normalized."
                )
            elif estimator.is_loaded:
                # The current observation is the as-of status: it is the latest look
                # the request supplies, and its timestamp is checked against the
                # prediction time above. Cohorts are keyed by exactly this value.
                outcome = estimator.estimate(
                    passenger_id=p_id,
                    asof_status=parsed,
                    class_code=journey.class_code,
                    quota_code=journey.quota_code,
                    # The as-of status carries the position; a status written without one
                    # gives None, which is answered from the cohort rather than banded as
                    # "first in queue".
                    asof_position=parsed.position,
                )
                if calibration is not None:
                    outcome = calibrate_outcome(calibration, outcome)
                if is_demonstration and outcome.basis is not None:
                    # The basis travels without the report around it, so it says so too.
                    outcome = replace(outcome, basis=f"synthetic=true {outcome.basis}")
                if outcome.abstention_reason is AbstentionReason.UNSUPPORTED_STATUS:
                    warnings.append(
                        f"Passenger {p_id[:8]}: status '{curr_obs.raw_status}' "
                        f"({parsed.normalized.value}) is outside the population this "
                        "target estimates."
                    )
            else:
                # No evidence base is available at all. Report the specific gate
                # that is closed rather than a generic "no model" message.
                outcome = make_abstention_outcome(
                    passenger_id=p_id,
                    reason=resolution.abstention_reason or AbstentionReason.NO_APPROVED_DATA,
                )

            passenger_outcomes.append(outcome)

        # Compute group outcome
        group_outcome = compute_group_outcomes(passenger_outcomes)

        supported_count = sum(1 for po in passenger_outcomes if po.is_supported())
        if not passenger_outcomes or supported_count == 0:
            evidence_coverage = "insufficient"
        elif supported_count == len(passenger_outcomes):
            evidence_coverage = "sufficient"
        else:
            evidence_coverage = "partial"

        if not passenger_outcomes:
            warnings.append(
                "No passengers were supplied, so there is nothing to estimate."
            )
        elif evidence_coverage == "partial":
            warnings.append(
                f"{supported_count} of {len(passenger_outcomes)} passengers have an "
                "estimate; the remainder abstained and the group outcome is "
                "unavailable."
            )

        return PredictionRecord(
            prediction_id=str(uuid.uuid4()),
            target=target,
            prediction_at=effective_prediction_at,
            created_at=now,
            model_version=model_version,
            feature_schema_version=feature_schema_version,
            passenger_outcomes=passenger_outcomes,
            group_outcome=group_outcome,
            evidence_coverage=evidence_coverage,
            limitations=limitations,
            warnings=warnings,
            is_demonstration=is_demonstration,
        )
