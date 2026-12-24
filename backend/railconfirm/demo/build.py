"""Build the demonstration: generate, gate, fit, compare, calibrate, evaluate, write.

Everything after generation is the ordinary training path. The generated file gets a
manifest and goes through ``load_approved_dataset``, the chronological split, the locked-
period comparison and the validation-only calibration that a real dataset would — so the
demonstration exercises those rules instead of describing them. What differs is the end:
the artifact is written as ``synthetic_demonstration``, which only a server in
demonstration mode will answer from (ADR-0053).

Output layout under the chosen directory (Git-ignored by default)::

    demo_dataset.csv          generated rows, labelled synthetic
    demo_dataset.yaml         manifest with hash, permitted uses and decision
    models/<version>.json     one artifact per prediction target
    reports/<version>.json    evaluation report for each artifact
    reports/comparison.json   baseline against the position model
    MODEL_CARD.md             readable summary of the above
    build.json                fingerprint of the code and seed that produced the rest
"""

from __future__ import annotations

import csv
import hashlib
import io
import json
from dataclasses import dataclass, replace
from pathlib import Path

from railconfirm.data._io import atomic_write_json
from railconfirm.data.manifest import (
    AllowedUses,
    DecisionRecord,
    SourceRecord,
    generate_manifest,
    write_manifest,
)
from railconfirm.demo.world import (
    DEMO_BOOKINGS_PER_DATE,
    DEMO_COLUMNS,
    DEMO_JOURNEY_DATES,
    DEMO_SEED,
    generate_rows,
)
from railconfirm.domain.exceptions import DatasetValidationError
from railconfirm.domain.prediction import PredictionTarget
from railconfirm.inference.artifacts import (
    ESTIMATOR_HISTORICAL_FREQUENCY,
    PROMOTION_DEMONSTRATION,
)
from railconfirm.inference.queue import QUEUE_ESTIMATOR_ID
from railconfirm.training.calibration import CalibrationEvidence, fit_and_measure
from railconfirm.training.compare import ModelComparisonResult, run_model_comparison
from railconfirm.training.dataset import ApprovedDataset, load_approved_dataset
from railconfirm.training.fitter import (
    FittedBaseline,
    fit_baseline,
    with_calibration,
    write_fitted_artifact,
)
from railconfirm.training.metrics import Scorecard, evaluation_provenance, score_partition
from railconfirm.training.report import (
    EvaluationReport,
    build_comparison_report,
    build_report,
    write_comparison_report,
    write_report,
)

DEMO_DATASET_ID = "synthetic-demonstration-v1"
DEMO_RECORDED_ON = "2026-12-24"
"""Fixed date written into the manifest and reports, so a rebuild is byte-identical."""

DEMO_VERSIONS: dict[PredictionTarget, str] = {
    PredictionTarget.FINAL_CHART_CNF: "demo_v1",
    PredictionTarget.FINAL_CHART_CNF_OR_RAC: "demo_v1_cnf_or_rac",
}

SYNTHETIC_MARK = "# SYNTHETIC DATA - COMPUTER GENERATED - NOT RAILWAY OBSERVATIONS"

STAMP_NAME = "build.json"
_PACKAGE_ROOT = Path(__file__).resolve().parent.parent
_FINGERPRINTED_PACKAGES = ("data", "demo", "domain", "inference", "training")


def build_fingerprint(seed: int = DEMO_SEED) -> str:
    """Hash of the seed and of every module that can change what a build produces."""
    digest = hashlib.sha256(f"seed={seed}".encode())
    for package in _FINGERPRINTED_PACKAGES:
        for path in sorted((_PACKAGE_ROOT / package).glob("*.py")):
            digest.update(f"{package}/{path.name}".encode())
            digest.update(path.read_bytes())
    return digest.hexdigest()


def is_current(directory: Path, *, seed: int = DEMO_SEED) -> bool:
    """True when ``directory`` holds a finished build made by exactly this code."""
    root = Path(directory)
    if not all((root / "models" / f"{name}.json").is_file() for name in DEMO_VERSIONS.values()):
        return False
    try:
        stamp = json.loads((root / STAMP_NAME).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return False
    return isinstance(stamp, dict) and stamp.get("fingerprint") == build_fingerprint(seed)


@dataclass(frozen=True)
class DemoBuild:
    """Where one build wrote its output, and what it measured."""

    directory: Path
    dataset_path: Path
    models_dir: Path
    model_card_path: Path
    rows: int
    estimator: str
    comparison_outcome: str
    scorecards: dict[str, Scorecard]
    """Locked-test scorecard per artifact version."""


def write_demo_dataset(
    directory: Path,
    *,
    seed: int = DEMO_SEED,
    journey_dates: int = DEMO_JOURNEY_DATES,
    bookings_per_date: int = DEMO_BOOKINGS_PER_DATE,
) -> tuple[Path, Path]:
    """Write the generated rows and a manifest that says exactly what they are."""
    directory.mkdir(parents=True, exist_ok=True)
    buffer = io.StringIO(newline="")
    buffer.write(SYNTHETIC_MARK + "\n")
    writer = csv.DictWriter(buffer, fieldnames=DEMO_COLUMNS, lineterminator="\n")
    writer.writeheader()
    writer.writerows(
        generate_rows(seed, journey_dates=journey_dates, bookings_per_date=bookings_per_date)
    )
    dataset_path = directory / "demo_dataset.csv"
    dataset_path.write_text(buffer.getvalue(), encoding="utf-8", newline="\n")

    manifest = generate_manifest(
        dataset_path,
        dataset_id=DEMO_DATASET_ID,
        title="Computer-generated bookings for the software demonstration",
        retrieved_on=DEMO_RECORDED_ON,
        source=SourceRecord(
            publisher="RailConfirm demonstration generator",
            retrieved_on=DEMO_RECORDED_ON,
            source_register_entry="backend/railconfirm/demo/world.py",
            terms_url="https://www.apache.org/licenses/LICENSE-2.0",
            licence_name="Apache-2.0 (generated by this repository)",
            licence_review_status="approved",
            allowed_uses=AllowedUses(
                local_inspection="permitted",
                transformation="permitted",
                model_training="permitted",
                # A figure measured on invented rows is not a result anyone may publish.
                aggregate_metric_publication="prohibited",
                commercial_deployment="prohibited",
                redistribution="permitted",
            ),
            attribution_requirements="none",
        ),
        decision=DecisionRecord(
            reviewed_by="railconfirm.demo generator (automatic; no human review)",
            reviewed_on=DEMO_RECORDED_ON,
            decision="approved",
            rationale=(
                "Generated rows with no source, person or railway behind them, accepted "
                "for the software demonstration only (ADR-0053). This is not an approval "
                "of any real dataset and cannot be reused for one."
            ),
        ),
    )
    manifest_path = write_manifest(manifest, directory / "demo_dataset.yaml", overwrite=True)
    return dataset_path, manifest_path


def _calibrated(
    fitted: FittedBaseline, dataset: ApprovedDataset, target: str
) -> tuple[FittedBaseline, CalibrationEvidence | None]:
    """Add the calibration layer when validation supports one, and keep the table otherwise."""
    try:
        evidence = fit_and_measure(
            fitted,
            dataset_id=dataset.dataset_id,
            dataset_sha256=dataset.sha256,
            source_reference=fitted.metadata.source_reference,
            approval_status=fitted.metadata.data_approval_status,
            is_synthetic=True,
            mapping_version=fitted.metadata.status_mapping_version,
            target=target,
        )
    except DatasetValidationError:
        # Refused because it did not improve validation: the documented outcome is an
        # uncalibrated artifact, which says so in its own limitations.
        return fitted, None
    return with_calibration(fitted, evidence.spec), evidence


def _evaluate(
    fitted: FittedBaseline,
    dataset: ApprovedDataset,
    target: str,
    calibration: CalibrationEvidence | None,
) -> EvaluationReport:
    estimator = fitted.estimator_for(
        evaluation_provenance(
            dataset.dataset_id,
            dataset.sha256,
            fitted.metadata.source_reference,
            fitted.metadata.data_approval_status,
            is_synthetic=True,
            mapping_version=fitted.metadata.status_mapping_version,
            fitted_from=fitted.metadata.trained_from,
            fitted_to=fitted.metadata.trained_to,
        )
    )
    validation, test = (
        score_partition(
            frame,
            estimator,
            prevalence=fitted.prevalence,
            partition=name,
            target=target,
            calibration=fitted.metadata.calibration,
        )
        for name, frame in (("validation", fitted.split.val), ("test", fitted.split.test))
    )
    return build_report(
        metadata=fitted.metadata,
        dataset_id=dataset.dataset_id,
        dataset_sha256=dataset.sha256,
        dataset_rows=dataset.report.total_rows,
        fit=fitted.summary,
        split=fitted.split,
        validation=validation,
        test=test,
        generated_on=DEMO_RECORDED_ON,
        calibration=calibration,
    )


def build_demo(
    directory: Path,
    *,
    seed: int = DEMO_SEED,
    journey_dates: int = DEMO_JOURNEY_DATES,
    bookings_per_date: int = DEMO_BOOKINGS_PER_DATE,
) -> DemoBuild:
    """Run the whole demonstration build into ``directory``, replacing an earlier one."""
    root = Path(directory)
    # Removed first and written last, so an interrupted build never looks finished.
    (root / STAMP_NAME).unlink(missing_ok=True)
    dataset_path, manifest_path = write_demo_dataset(
        root, seed=seed, journey_dates=journey_dates, bookings_per_date=bookings_per_date
    )
    dataset = load_approved_dataset(
        dataset_path, manifest_path, allow_synthetic_for_testing=True
    )
    if dataset.eligibility_relaxed:
        raise DatasetValidationError(
            "The generated dataset does not meet the ordinary intake thresholds, so the "
            "demonstration would show a relaxed gate rather than the real one: "
            + "; ".join(dataset.report.eligibility_findings)
        )

    primary = PredictionTarget.FINAL_CHART_CNF.value
    comparison = run_model_comparison(
        dataset,
        baseline=fit_baseline(dataset, version="demo_compare_base", target=primary),
        candidate=fit_baseline(
            dataset,
            version="demo_compare_cand",
            target=primary,
            estimator=QUEUE_ESTIMATOR_ID,
        ),
    )
    # The comparison decides, as it would for a real dataset: the position model is used
    # only when it wins the locked period.
    estimator = (
        QUEUE_ESTIMATOR_ID
        if comparison.verdict.outcome == "candidate"
        else ESTIMATOR_HISTORICAL_FREQUENCY
    )
    reports_dir = root / "reports"
    write_comparison_report(
        build_comparison_report(
            comparison,
            dataset_id=dataset.dataset_id,
            dataset_sha256=dataset.sha256,
            dataset_rows=dataset.report.total_rows,
            is_synthetic=True,
            generated_on=DEMO_RECORDED_ON,
        ),
        reports_dir / "comparison.json",
    )

    models_dir = root / "models"
    reports: list[EvaluationReport] = []
    scorecards: dict[str, Scorecard] = {}
    for target, version in DEMO_VERSIONS.items():
        fitted = fit_baseline(
            dataset,
            version=version,
            target=target.value,
            estimator=estimator,
            notes="Synthetic software demonstration (ADR-0053). Not a railway model.",
        )
        fitted, evidence = _calibrated(fitted, dataset, target.value)
        fitted = replace(
            fitted, metadata=replace(fitted.metadata, promotion=PROMOTION_DEMONSTRATION)
        )
        write_fitted_artifact(fitted, models_dir / f"{version}.json")
        report = _evaluate(fitted, dataset, target.value, evidence)
        write_report(report, reports_dir / f"{version}.json")
        reports.append(report)
        if report.test is not None:
            scorecards[version] = report.test

    card_path = root / "MODEL_CARD.md"
    card_path.write_text(
        render_model_card(reports, comparison, dataset, seed=seed),
        encoding="utf-8",
        newline="\n",
    )
    if (journey_dates, bookings_per_date) == (DEMO_JOURNEY_DATES, DEMO_BOOKINGS_PER_DATE):
        atomic_write_json(root / STAMP_NAME, {"fingerprint": build_fingerprint(seed), "seed": seed})
    return DemoBuild(
        directory=root,
        dataset_path=dataset_path,
        models_dir=models_dir,
        model_card_path=card_path,
        rows=dataset.report.total_rows,
        estimator=estimator,
        comparison_outcome=comparison.verdict.outcome,
        scorecards=scorecards,
    )


def _number(value: float | None) -> str:
    return "not scored" if value is None else f"{value:.4f}"


def render_model_card(
    reports: list[EvaluationReport],
    comparison: ModelComparisonResult,
    dataset: ApprovedDataset,
    *,
    seed: int,
) -> str:
    """Summarise the build from its own reports; no number here is typed by hand."""
    lines = [
        "# Model card: synthetic demonstration",
        "",
        "**This is not a railway model.** Every row it was fitted and scored on was "
        "generated by `backend/railconfirm/demo/world.py` from invented rules. The figures "
        "below say how well the pipeline recovered those rules, and nothing about real "
        "tickets. They must not be quoted as accuracy.",
        "",
        "## Data",
        "",
        f"- Dataset: `{dataset.dataset_id}`, seed `{seed}`, SHA-256 `{dataset.sha256}`",
        f"- Rows: {dataset.report.total_rows} passengers, "
        f"{dataset.frame['booking_group_id'].nunique()} bookings, "
        f"{dataset.report.distinct_journey_dates} journey dates",
        "- Permitted use: running the software. Publishing its metrics is recorded as "
        "prohibited in the manifest.",
        "",
        "## Choice of estimator",
        "",
        f"- Baseline `{comparison.baseline_estimator}` against candidate "
        f"`{comparison.candidate_estimator}`, judged on the locked period (ADR-0021)",
        f"- Verdict: **{comparison.verdict.outcome}**",
        "",
        "## Locked-period scores on generated rows",
        "",
        "| Version | Target | Rows scored | Coverage | Event Brier | Base-rate Brier | Calibrated |",
        "|---|---|---|---|---|---|---|",
    ]
    for report in reports:
        card = report.test
        if card is None:
            continue
        lines.append(
            f"| `{report.model_version}` | `{report.target}` | {card.scored_rows} of "
            f"{card.rows} | {card.coverage:.1%} | {_number(card.event_brier)} | "
            f"{_number(card.event_baseline_brier)} | "
            f"{'yes' if card.calibration_applied else 'no'} |"
        )
    lines += [
        "",
        "Lower is better. Full scorecards, reliability bands and per-segment calibration are "
        "in `reports/`.",
        "",
        "## Limits",
        "",
        "- Served only when `RAILCONFIRM_DEMO_MODE=true`; the registry reports "
        "`demonstration`, never `ready`.",
        "- Covers SL, 3A and 2A in general quota, and SL and 3A in tatkal. Anything else "
        "abstains.",
        "- Train number, stations and date do not change the answer: this estimator does not "
        "read them.",
        "- `CKWL` stays unmapped (ADR-0009), so the form's unmapped-code example abstains here "
        "too.",
        "",
    ]
    return "\n".join(lines)
