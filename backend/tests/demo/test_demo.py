"""The synthetic demonstration: it works, it is reproducible, and it cannot pass for real.

The build here is smaller than the shipped one so the suite stays quick; the full-size
build runs in scripts/smoke_full_stack.py.
"""

from __future__ import annotations

import importlib.util
import json
import os
import signal
import subprocess
import sys
import threading
from dataclasses import replace
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from railconfirm.api.app import create_app
from railconfirm.config import REPO_ROOT, Settings, settings
from railconfirm.data.manifest import parse_manifest
from railconfirm.demo import build as demo_build
from railconfirm.demo.__main__ import main
from railconfirm.demo.build import DEMO_VERSIONS, DemoBuild, build_demo, is_current
from railconfirm.demo.world import QUEUE_RULES, _status, generate_rows
from railconfirm.domain.prediction import AbstentionReason, PredictionTarget
from railconfirm.inference.artifacts import (
    PROMOTION_DEMONSTRATION,
    build_artifact_document,
    load_artifact,
)
from railconfirm.inference.engine import DEMONSTRATION_NOTICE, InferenceEngine
from railconfirm.inference.registry import ArtifactStatus, ModelRegistry
from railconfirm.storage.predictions import PredictionStore
from railconfirm.training.dataset import TrainingDataError, load_approved_dataset
from tests.conftest import valid_payload

SMALL = {"journey_dates": 40, "bookings_per_date": 40}
CNF = PredictionTarget.FINAL_CHART_CNF
CNF_OR_RAC = PredictionTarget.FINAL_CHART_CNF_OR_RAC


@pytest.fixture(scope="module")
def demo(tmp_path_factory) -> DemoBuild:
    return build_demo(tmp_path_factory.mktemp("demo"), **SMALL)


def demo_registry(models_dir: Path, **overrides) -> ModelRegistry:
    options = {
        "active_version": DEMO_VERSIONS[CNF],
        "active_version_cnf_or_rac": DEMO_VERSIONS[CNF_OR_RAC],
        "demo_mode": True,
        **overrides,
    }
    return ModelRegistry(models_dir=models_dir, **options)


def client_for(registry: ModelRegistry, **options) -> TestClient:
    return TestClient(create_app(engine=InferenceEngine(registry=registry), **options))


# ── Generation ─────────────────────────────────────────────────────────────────


def test_generated_rows_are_reproducible_and_all_marked_synthetic():
    rows = generate_rows(3, journey_dates=5, bookings_per_date=20)
    assert rows == generate_rows(3, journey_dates=5, bookings_per_date=20)
    assert rows != generate_rows(4, journey_dates=5, bookings_per_date=20)
    assert {row["is_synthetic"] for row in rows} == {"true"}


def test_a_group_never_clears_out_of_order():
    """Members queue consecutively, so a later one cannot do better than an earlier one."""
    order = {"CNF": 0, "RAC": 1, "WL": 2}
    groups: dict[str, list[int]] = {}
    for row in generate_rows(5, journey_dates=10, bookings_per_date=40):
        final = row["final_chart_status"]
        if final == "CAN":
            continue
        kind = "CNF" if final == "CNF" else "RAC" if final.startswith("RAC") else "WL"
        groups.setdefault(row["booking_group_id"], []).append(order[kind])
    assert any(len(members) > 1 for members in groups.values())
    assert all(members == sorted(members) for members in groups.values())


@pytest.mark.parametrize(
    ("rank", "expected"), [(0, "CNF"), (-4, "CNF"), (1, "RAC/1"), (24, "RAC/24"), (25, "GNWL/1")]
)
def test_rank_is_written_as_a_ticket_status(rank, expected):
    assert _status(rank, QUEUE_RULES[0]) == expected


def test_generator_refuses_an_empty_world():
    with pytest.raises(ValueError, match="positive"):
        generate_rows(journey_dates=0)


# ── Build ──────────────────────────────────────────────────────────────────────


def test_a_rebuild_is_byte_identical(demo, tmp_path):
    again = build_demo(tmp_path, **SMALL)
    files = sorted(p.relative_to(demo.directory) for p in demo.directory.rglob("*") if p.is_file())
    assert files == sorted(p.relative_to(tmp_path) for p in tmp_path.rglob("*") if p.is_file())
    for name in files:
        assert (demo.directory / name).read_bytes() == (again.directory / name).read_bytes(), name


def test_the_manifest_claims_no_human_review_and_forbids_publishing_metrics(demo):
    manifest = parse_manifest(
        (demo.directory / "demo_dataset.yaml").read_text(encoding="utf-8")
    )
    assert "no human review" in (manifest.decision.reviewed_by or "")
    assert manifest.source.allowed_uses.aggregate_metric_publication == "prohibited"
    assert manifest.source.allowed_uses.commercial_deployment == "prohibited"


def test_the_ordinary_training_gate_still_refuses_the_generated_file(demo):
    with pytest.raises(TrainingDataError, match="is_synthetic"):
        load_approved_dataset(demo.dataset_path, demo.directory / "demo_dataset.yaml")


def test_the_model_card_says_what_it_is_not(demo):
    card = demo.model_card_path.read_text(encoding="utf-8")
    assert "This is not a railway model" in card
    for version in DEMO_VERSIONS.values():
        assert version in card


def test_a_partial_or_foreign_build_is_not_current(demo, tmp_path):
    # The small build is deliberately unstamped: it is not what the launcher ships.
    assert not is_current(demo.directory)
    assert not is_current(tmp_path)


def test_a_stamped_build_goes_stale_with_the_seed(demo, tmp_path):
    (tmp_path / "models").mkdir()
    for version in DEMO_VERSIONS.values():
        (tmp_path / "models" / f"{version}.json").write_text("{}", encoding="utf-8")
    stamp = tmp_path / demo_build.STAMP_NAME
    stamp.write_text(
        json.dumps({"fingerprint": demo_build.build_fingerprint()}), encoding="utf-8"
    )
    assert is_current(tmp_path)
    assert not is_current(tmp_path, seed=1)
    stamp.write_text("not json", encoding="utf-8")
    assert not is_current(tmp_path)


def test_the_command_reports_what_it_built(demo, tmp_path, monkeypatch, capsys):
    monkeypatch.setattr("railconfirm.demo.__main__.build_demo", lambda out, seed: demo)
    assert main(["build", "--out", str(tmp_path)]) == 0
    assert "not railway accuracy" in capsys.readouterr().out
    monkeypatch.setattr("railconfirm.demo.__main__.is_current", lambda out, seed: True)
    assert main(["build", "--out", str(tmp_path), "--if-stale"]) == 0
    assert "up to date" in capsys.readouterr().out


def test_the_command_reports_a_refusal(tmp_path, monkeypatch, capsys):
    def refuse(out, seed):
        raise TrainingDataError("nope")

    monkeypatch.setattr("railconfirm.demo.__main__.build_demo", refuse)
    assert main(["build", "--out", str(tmp_path)]) == 1
    assert "Refused: nope" in capsys.readouterr().err


# ── Who may serve it ───────────────────────────────────────────────────────────


def test_demonstration_mode_is_off_by_default():
    assert type(settings).model_fields["demo_mode"].default is False


def test_an_ordinary_server_refuses_the_demonstration_artifact(demo):
    resolution = demo_registry(demo.models_dir, demo_mode=False).resolve(CNF)
    assert resolution.status is ArtifactStatus.NOT_PROMOTED
    assert resolution.estimator() is None
    assert resolution.abstention_reason is AbstentionReason.NO_TRAINED_MODEL


def test_a_demonstration_is_never_ready(demo):
    resolution = demo_registry(demo.models_dir).resolve(CNF)
    assert resolution.status is ArtifactStatus.DEMONSTRATION
    assert resolution.is_demonstration
    assert not resolution.is_ready


@pytest.mark.parametrize(
    ("changes", "status", "detail"),
    [
        ({"promotion": "approved_for_local_use"}, ArtifactStatus.NOT_PROMOTED, "promotion is"),
        ({"promotion": "candidate"}, ArtifactStatus.NOT_PROMOTED, "promotion is"),
        ({"is_synthetic": False}, ArtifactStatus.NOT_PROMOTED, "is_synthetic"),
        ({"version": "model_v1"}, ArtifactStatus.NOT_PROMOTED, "does not start with"),
        ({"data_approval_status": "candidate"}, ArtifactStatus.DATA_NOT_APPROVED, "approval"),
    ],
)
def test_a_demonstration_server_serves_nothing_else(demo, tmp_path, changes, status, detail):
    """A real artifact must not be answered by a server that labels everything synthetic."""
    source = load_artifact(
        demo.models_dir / "demo_v1.json",
        expected_version="demo_v1",
        expected_target=CNF.value,
        max_bytes=settings.max_artifact_bytes,
    )
    metadata = replace(source.metadata, **changes)
    (tmp_path / f"{metadata.version}.json").write_text(
        build_artifact_document(metadata, source.cohorts, source.bands or None), encoding="utf-8"
    )
    resolution = demo_registry(tmp_path, active_version=metadata.version).resolve(CNF)
    assert resolution.status is status
    assert detail in resolution.detail
    assert resolution.estimator() is None


def test_an_artifact_file_cannot_grant_itself_the_right_to_answer(demo):
    document = json.loads((demo.models_dir / "demo_v1.json").read_text(encoding="utf-8"))
    assert document["metadata"]["promotion"] == PROMOTION_DEMONSTRATION
    assert "demonstration" not in document["metadata"]
    artifact = demo_registry(demo.models_dir).resolve(CNF).artifact
    assert artifact is not None
    assert not artifact.metadata.provenance().approved_for_estimation()


# ── One version per target ─────────────────────────────────────────────────────


def test_each_target_is_answered_by_its_own_artifact(demo):
    registry = demo_registry(demo.models_dir)
    for target, version in DEMO_VERSIONS.items():
        assert registry.resolve(target).version == version


def test_without_a_second_version_the_main_one_is_refused_for_the_other_target(demo):
    registry = demo_registry(demo.models_dir, active_version_cnf_or_rac=None)
    resolution = registry.resolve(CNF_OR_RAC)
    assert resolution.status is ArtifactStatus.ARTIFACT_INVALID
    assert "different questions" in resolution.detail


def test_the_second_version_is_read_from_settings(demo, monkeypatch):
    monkeypatch.setattr(settings, "models_dir", demo.models_dir)
    monkeypatch.setattr(settings, "demo_mode", True)
    monkeypatch.setattr(settings, "active_model_version", "demo_v1")
    monkeypatch.setattr(settings, "active_model_version_cnf_or_rac", "demo_v1_cnf_or_rac")
    assert ModelRegistry().resolve(CNF_OR_RAC).is_demonstration


@pytest.mark.parametrize("blank", ["", "  "])
def test_a_blank_second_version_means_unset(monkeypatch, blank):
    # What uncommenting the line in .env.example without a value produces.
    monkeypatch.setenv("RAILCONFIRM_ACTIVE_MODEL_VERSION_CNF_OR_RAC", blank)
    assert Settings().active_model_version_cnf_or_rac is None


# ── What a client sees ─────────────────────────────────────────────────────────


@pytest.mark.parametrize("target", list(PredictionTarget))
def test_every_part_of_an_answer_says_it_is_synthetic(demo, target):
    client = client_for(demo_registry(demo.models_dir))
    body = client.post("/v1/predictions/manual", json=valid_payload(target=target.value)).json()
    assert body["is_supported"] is True
    assert body["is_demonstration"] is True
    assert body["demonstration_notice"] == DEMONSTRATION_NOTICE == body["limitations"][0]
    assert body["registry_status"] == "demonstration"
    assert body["model_version"].startswith("demo_")
    assert body["passenger_outcomes"][0]["basis"].startswith("synthetic=true ")


def test_an_ordinary_answer_carries_no_demonstration_label(client):
    body = client.post("/v1/predictions/manual", json=valid_payload()).json()
    assert body["is_demonstration"] is False
    assert body["demonstration_notice"] is None
    assert client.get("/v1/health").json()["demonstration_mode"] is False


def test_health_never_calls_a_demonstration_an_available_model(demo):
    health = client_for(demo_registry(demo.models_dir)).get("/v1/health").json()
    assert health["demonstration_mode"] is True
    assert health["model_available"] is False
    assert health["model_version"] == "demo_v1"
    assert health["registry_status"] == "demonstration"


def test_a_stored_demonstration_report_reopens_with_its_labels(demo, tmp_path):
    store = PredictionStore(tmp_path / "history.sqlite3", retention_days=1)
    with client_for(demo_registry(demo.models_dir), prediction_store=store) as client:
        served = client.post("/v1/predictions/manual", json=valid_payload(persist=True)).json()
        reopened = client.get(served["report_url"]).json()
        listed = client.get("/v1/predictions").json()["reports"]
    assert reopened["is_demonstration"] is True
    assert reopened["demonstration_notice"] == DEMONSTRATION_NOTICE
    assert listed[0]["model_version"] == "demo_v1"


def test_an_unmapped_status_still_abstains(demo):
    payload = valid_payload(passengers=[{"original_status": "CKWL/9", "current_status": "CKWL/4"}])
    body = client_for(demo_registry(demo.models_dir)).post(
        "/v1/predictions/manual", json=payload
    ).json()
    assert body["passenger_outcomes"][0]["abstention_reason"] == "unknown_status"
    assert body["passenger_outcomes"][0]["p_cnf"] is None


# ── Launcher ───────────────────────────────────────────────────────────────────


@pytest.fixture(scope="module")
def launcher():
    spec = importlib.util.spec_from_file_location(
        "run_local", REPO_ROOT / "scripts" / "run_local.py"
    )
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_the_launcher_names_the_versions_the_build_writes(launcher):
    env = launcher.backend_environment(demo=True, frontend_port=3000)
    assert env["RAILCONFIRM_ACTIVE_MODEL_VERSION"] == DEMO_VERSIONS[CNF]
    assert env["RAILCONFIRM_ACTIVE_MODEL_VERSION_CNF_OR_RAC"] == DEMO_VERSIONS[CNF_OR_RAC]


def test_the_launcher_turns_nothing_on_without_the_demo_flag(launcher, monkeypatch):
    switches = (
        "DEMO_MODE",
        "ACTIVE_MODEL_VERSION",
        "PERSIST_PREDICTIONS",
        "OPERATOR_ENABLED",
        "OUTCOME_JOURNAL",
    )
    for name in switches:
        monkeypatch.delenv(f"RAILCONFIRM_{name}", raising=False)
    env = launcher.backend_environment(demo=False, frontend_port=3000)
    added = {name for name in env if name.startswith("RAILCONFIRM_")}
    assert "RAILCONFIRM_DEMO_MODE" not in added
    assert "RAILCONFIRM_ACTIVE_MODEL_VERSION" not in added
    assert "RAILCONFIRM_PERSIST_PREDICTIONS" not in added
    assert "RAILCONFIRM_OPERATOR_ENABLED" not in added
    assert "RAILCONFIRM_OUTCOME_JOURNAL" not in added


def test_the_journal_flag_turns_on_the_journal_alone(launcher, monkeypatch):
    monkeypatch.delenv("RAILCONFIRM_DEMO_MODE", raising=False)
    env = launcher.backend_environment(demo=False, frontend_port=3000, journal=True)
    assert env["RAILCONFIRM_OUTCOME_JOURNAL"] == "true"
    assert "RAILCONFIRM_DEMO_MODE" not in env


def test_the_launcher_reports_a_busy_port_in_words(launcher):
    import socket

    with socket.socket() as holder:
        holder.bind(("127.0.0.1", 0))
        holder.listen()
        with pytest.raises(launcher.SetupError, match="already in use.*--backend-port"):
            launcher.require_free_port(holder.getsockname()[1], "--backend-port")


@pytest.mark.parametrize(
    ("health", "expected"),
    [
        ({"demonstration_mode": True, "model_available": False}, "SYNTHETIC DEMONSTRATION"),
        ({"model_available": True, "model_version": "v7"}, "approved model v7"),
        ({"model_available": False, "registry_status": "no_active_version"}, "abstain"),
    ],
)
def test_the_launcher_describes_the_mode_the_server_reports(launcher, health, expected):
    assert expected in launcher.describe_mode(health)[0]


@pytest.mark.skipif(os.name == "nt", reason="POSIX signals")
def test_closing_the_terminal_stops_the_launcher_like_ctrl_c(launcher):
    assert {signal.SIGINT, signal.SIGTERM, signal.SIGHUP} == set(launcher.stop_signals())


@pytest.mark.skipif(os.name == "nt", reason="POSIX signals")
def test_a_second_ctrl_c_still_stops_every_server(launcher):
    slow_to_stop = (
        "import signal, sys, time\n"
        "signal.signal(signal.SIGTERM, lambda *_: (time.sleep(1), sys.exit(0)))\n"
        "print('up', flush=True)\n"
        "time.sleep(60)\n"
    )
    previous = {signum: signal.getsignal(signum) for signum in launcher.stop_signals()}
    servers = [
        subprocess.Popen(
            [sys.executable, "-c", slow_to_stop], stdout=subprocess.PIPE, start_new_session=True
        )
        for _ in range(2)
    ]
    again = threading.Timer(0.3, os.kill, (os.getpid(), signal.SIGINT))
    try:
        for server in servers:
            server.stdout.readline()
        again.start()
        launcher.stop_all(servers)
        assert [server.poll() for server in servers] == [0, 0]
    finally:
        again.join()
        for signum, handler in previous.items():
            signal.signal(signum, handler)
        for server in servers:
            server.kill()
            server.wait()
            server.stdout.close()
