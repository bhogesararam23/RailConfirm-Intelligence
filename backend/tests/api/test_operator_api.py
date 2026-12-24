"""Tests for operator API endpoints and security boundaries (ADR-0050/0051)."""

from __future__ import annotations

from pathlib import Path

import pytest
from starlette.testclient import TestClient

from railconfirm.api.app import create_app
from railconfirm.data.operator import OperatorService
from railconfirm.data.prospective import ProspectiveBatch, ReviewStatus


@pytest.fixture
def test_operator_ws(tmp_path: Path) -> Path:
    ws = tmp_path / "operator_test_ws"
    ws.mkdir(parents=True, exist_ok=True)
    return ws


def test_operator_api_disabled_by_default() -> None:
    # Default app with no operator_enabled flag
    app = create_app()
    client = TestClient(app)

    response = client.get("/v1/operator/status")
    assert response.status_code == 403
    payload = response.json()
    assert payload["error"] == "Operator mode is disabled. To enable locally, set RAILCONFIRM_OPERATOR_ENABLED=true."
    assert payload["details"][0]["code"] == "OPERATOR_DISABLED"


def test_operator_api_refuses_non_local_client(test_operator_ws: Path) -> None:
    service = OperatorService.from_directory(test_operator_ws)
    app = create_app(operator_enabled=True, operator_service=service)
    # Simulate an external client IP
    client = TestClient(app, client=("192.168.1.100", 54321))

    response = client.get("/v1/operator/status")
    assert response.status_code == 403
    payload = response.json()
    assert payload["details"][0]["code"] == "LOCAL_OPERATOR_REQUIRED"
    assert "192.168.1.100" in payload["error"]


def test_operator_api_lifecycle_and_security_controls(test_operator_ws: Path) -> None:
    service = OperatorService.from_directory(test_operator_ws)
    app = create_app(operator_enabled=True, operator_service=service)
    client = TestClient(app)

    # 1. Status endpoint
    status_resp = client.get("/v1/operator/status")
    assert status_resp.status_code == 200
    status_data = status_resp.json()
    assert status_data["operator_enabled"] is True
    assert status_data["batches_count"] == 0
    assert status_data["is_synthetic_environment"] is True

    # 2. Seed synthetic batch
    seed_resp = client.post("/v1/operator/batches/seed")
    assert seed_resp.status_code == 201
    batch_summary = seed_resp.json()
    batch_id = batch_summary["batch_id"]
    assert batch_summary["total_submissions"] == 8

    # 3. List batches
    list_resp = client.get("/v1/operator/batches")
    assert list_resp.status_code == 200
    list_data = list_resp.json()
    assert list_data["count"] == 1
    assert list_data["batches"][0]["batch_id"] == batch_id

    # 4. Inspect batch
    inspect_resp = client.get(f"/v1/operator/batches/{batch_id}")
    assert inspect_resp.status_code == 200
    inspect_data = inspect_resp.json()
    assert inspect_data["summary"]["batch_id"] == batch_id
    assert inspect_data["pii_scan"]["passed"] is True
    assert len(inspect_data["submissions"]) == 8

    # 4b. Inspect non-existent batch gives 404
    missing_resp = client.get("/v1/operator/batches/NON_EXISTENT_BATCH")
    assert missing_resp.status_code == 404
    assert missing_resp.json()["details"][0]["code"] == "BATCH_NOT_FOUND"

    # 5. Review submission - valid approval
    sub_id_1 = inspect_data["submissions"][0]["submission_id"]
    sub_id_2 = inspect_data["submissions"][1]["submission_id"]
    rev_resp = client.post(
        f"/v1/operator/batches/{batch_id}/review",
        json={
            "submission_id": sub_id_1,
            "action": "approved",
            "reviewer": "test_operator",
            "rationale": "Verified synthetic test record.",
        },
    )
    assert rev_resp.status_code == 200
    rev_data = rev_resp.json()
    assert rev_data["action"] == "approved"
    assert rev_data["batch_summary"]["approved_count"] == 1

    # Approve second submission
    client.post(
        f"/v1/operator/batches/{batch_id}/review",
        json={
            "submission_id": sub_id_2,
            "action": "approved",
            "reviewer": "test_operator",
            "rationale": "Second approved record.",
        },
    )

    # 5b. Review submission - PII in rationale rejected with 400
    pii_rev_resp = client.post(
        f"/v1/operator/batches/{batch_id}/review",
        json={
            "submission_id": inspect_data["submissions"][2]["submission_id"],
            "action": "approved",
            "reviewer": "test_operator",
            "rationale": "Passenger email is test.passenger@example.com for communication.",
        },
    )
    assert pii_rev_resp.status_code == 400
    assert pii_rev_resp.json()["details"][0]["code"] == "PERSONAL_DATA_DETECTED"

    # 6. Export preview
    preview_resp = client.get(f"/v1/operator/batches/{batch_id}/export-preview")
    assert preview_resp.status_code == 200
    prev_data = preview_resp.json()
    assert prev_data["approved_count"] == 2
    assert prev_data["booking_groups_count"] == 2

    # 7. Execute export
    export_resp = client.post(
        f"/v1/operator/batches/{batch_id}/export",
        json={"dataset_id": "TEST_DATASET_001"},
    )
    assert export_resp.status_code == 200
    exp_data = export_resp.json()
    assert exp_data["booking_groups_count"] == 2
    assert exp_data["lineage_status"] == "verified_in_sync"

    # 8. Check lineage
    lineage_resp = client.get(f"/v1/operator/batches/{batch_id}/lineage")
    assert lineage_resp.status_code == 200
    lin_data = lineage_resp.json()
    assert lin_data["is_synced"] is True
    assert lin_data["status"] == "verified_in_sync"

    # 9. Participant withdrawal
    withdraw_resp = client.post(
        f"/v1/operator/batches/{batch_id}/withdraw",
        json={
            "submission_id": sub_id_1,
            "reason": "Participant opted out via withdrawal request.",
            "operator": "test_operator",
        },
    )
    assert withdraw_resp.status_code == 200
    w_data = withdraw_resp.json()
    assert w_data["submission_id"] == sub_id_1
    assert w_data["batch_summary"]["withdrawn_count"] == 1

    # 10. The booking is erased and the export no longer carries it
    lineage = client.get(f"/v1/operator/batches/{batch_id}/lineage").json()
    assert lineage["is_synced"] is True
    submissions = client.get(f"/v1/operator/batches/{batch_id}").json()["submissions"]
    receipt = next(s for s in submissions if s["submission_id"] == sub_id_1)
    assert receipt["consent"]["withdrawn"] is True
    assert not {"train_number", "journey_date", "passengers"} & receipt.keys()

    # 11. Reconcile export
    reconcile_resp = client.post(f"/v1/operator/batches/{batch_id}/reconcile")
    assert reconcile_resp.status_code == 200
    rec_data = reconcile_resp.json()
    assert rec_data["reconciled_booking_groups"] == 1
    assert rec_data["lineage"]["is_synced"] is True

    # 12. Run synthetic rehearsal via API
    rehearsal_resp = client.post(
        "/v1/operator/rehearsal/run",
        json={},
    )
    assert rehearsal_resp.status_code == 200
    reh_data = rehearsal_resp.json()
    assert reh_data["report"]["software_rehearsal_passed"] is True
    assert reh_data["report"]["gate_count"] == 15
    assert "REAL-WORLD PILOT AUTHORIZED: NO" in reh_data["summary_text"]

    # 13. Get latest rehearsal report
    latest_reh_resp = client.get("/v1/operator/rehearsal/latest")
    assert latest_reh_resp.status_code == 200
    assert latest_reh_resp.json()["software_rehearsal_passed"] is True


# ── ADR-0051 hardening regressions ─────────────────────────────────────────────


@pytest.mark.parametrize(
    "headers",
    [
        {"X-Forwarded-For": "127.0.0.1"},
        {"X-Forwarded-For": "127.0.0.1, 127.0.0.1"},
        {"X-Real-IP": "127.0.0.1"},
        {"Forwarded": "for=127.0.0.1;proto=http;host=localhost"},
    ],
)
def test_forwarded_headers_cannot_spoof_loopback(
    test_operator_ws: Path, headers: dict[str, str]
) -> None:
    service = OperatorService.from_directory(test_operator_ws)
    app = create_app(operator_enabled=True, operator_service=service)
    # The real peer is external; only a spoofed forwarding header claims loopback.
    client = TestClient(app, client=("203.0.113.7", 40000))

    response = client.get("/v1/operator/status", headers=headers)
    assert response.status_code == 403
    assert response.json()["details"][0]["code"] == "LOCAL_OPERATOR_REQUIRED"


def test_operator_mutations_require_loopback(test_operator_ws: Path) -> None:
    service = OperatorService.from_directory(test_operator_ws)
    app = create_app(operator_enabled=True, operator_service=service)
    external = TestClient(app, client=("203.0.113.7", 40000))

    assert external.post("/v1/operator/batches/seed").status_code == 403
    assert external.post("/v1/operator/rehearsal/run", json={}).status_code == 403
    # No mutation may have been applied by the rejected external requests.
    assert OperatorService.from_directory(test_operator_ws).list_batches() == []


def test_operator_mutations_require_enabled_flag(test_operator_ws: Path) -> None:
    # Default app: operator mode is disabled, so a loopback client still cannot mutate.
    app = create_app(operator_service=OperatorService.from_directory(test_operator_ws))
    client = TestClient(app)

    assert client.post("/v1/operator/batches/seed").status_code == 403
    assert client.post("/v1/operator/rehearsal/run", json={}).status_code == 403


def test_operator_api_repeated_seed_returns_conflict(test_operator_ws: Path) -> None:
    service = OperatorService.from_directory(test_operator_ws)
    app = create_app(operator_enabled=True, operator_service=service)
    client = TestClient(app)

    first = client.post("/v1/operator/batches/seed")
    assert first.status_code == 201

    second = client.post("/v1/operator/batches/seed")
    assert second.status_code == 409
    assert second.json()["details"][0]["code"] == "BATCH_ALREADY_EXISTS"

    # The original batch must still exist after the refused seed.
    assert client.get("/v1/operator/batches").json()["count"] == 1


def test_operator_api_reviewer_pii_rejected(test_operator_ws: Path) -> None:
    service = OperatorService.from_directory(test_operator_ws)
    app = create_app(operator_enabled=True, operator_service=service)
    client = TestClient(app)
    batch_id = client.post("/v1/operator/batches/seed").json()["batch_id"]

    resp = client.post(
        f"/v1/operator/batches/{batch_id}/review",
        json={
            "submission_id": "SUB_REH_001",
            "action": "rejected",
            "reviewer": "operator@example.com",
            "rationale": "Clean rationale text.",
        },
    )
    assert resp.status_code == 400
    assert resp.json()["details"][0]["code"] == "PERSONAL_DATA_DETECTED"


def test_operator_api_withdrawal_pii_rejected(test_operator_ws: Path) -> None:
    service = OperatorService.from_directory(test_operator_ws)
    app = create_app(operator_enabled=True, operator_service=service)
    client = TestClient(app)
    batch_id = client.post("/v1/operator/batches/seed").json()["batch_id"]

    resp = client.post(
        f"/v1/operator/batches/{batch_id}/withdraw",
        json={
            "submission_id": "SUB_REH_001",
            "reason": "Reach the passenger at leak@example.com.",
            "operator": "test_operator",
        },
    )
    assert resp.status_code == 400
    assert resp.json()["details"][0]["code"] == "PERSONAL_DATA_DETECTED"


def test_operator_api_export_refuses_pii_tainted_batch(test_operator_ws: Path) -> None:
    service = OperatorService.from_directory(test_operator_ws)
    app = create_app(operator_enabled=True, operator_service=service)
    client = TestClient(app)
    batch_id = client.post("/v1/operator/batches/seed").json()["batch_id"]

    # Inject personal data directly into the persisted batch to simulate a file
    # that bypassed the review flow, then attempt to export it over the API.
    path = service.workspace.get_batch_path(batch_id)
    batch = ProspectiveBatch.load(path)
    batch.submissions[0].review_status = ReviewStatus.APPROVED
    batch.submissions[0].review_notes = "Call the passenger on 9876543210."
    batch.save(path)

    resp = client.post(
        f"/v1/operator/batches/{batch_id}/export",
        json={"dataset_id": "TEST_DATASET_PII"},
    )
    assert resp.status_code == 400
    assert resp.json()["details"][0]["code"] == "PERSONAL_DATA_DETECTED"


def test_operator_api_withdrawal_is_terminal(test_operator_ws: Path) -> None:
    """The HTTP review route cannot supersede a participant withdrawal.

    Regression: the review endpoint accepted any valid ``ReviewStatus``, so a
    ``rejected`` or ``quarantined`` decision overwrote the WITHDRAWN status of a
    submission whose consent was already withdrawn, and ``action="withdrawn"``
    produced a withdrawal with no consent flag and no audit record. A consent
    refusal was also labelled ``400 PERSONAL_DATA_DETECTED``, which misdescribes
    the failure to any client reading the code.
    """
    service = OperatorService.from_directory(test_operator_ws)
    app = create_app(operator_enabled=True, operator_service=service)
    client = TestClient(app)
    batch_id = client.post("/v1/operator/batches/seed").json()["batch_id"]
    inspection = client.get(f"/v1/operator/batches/{batch_id}").json()
    sub_id = inspection["submissions"][0]["submission_id"]

    withdrawn = client.post(
        f"/v1/operator/batches/{batch_id}/withdraw",
        json={
            "submission_id": sub_id,
            "reason": "Participant withdrew consent.",
            "operator": "privacy_officer",
        },
    )
    assert withdrawn.status_code == 200

    for action in ("rejected", "quarantined"):
        resp = client.post(
            f"/v1/operator/batches/{batch_id}/review",
            json={
                "submission_id": sub_id,
                "action": action,
                "reviewer": "operator_alpha",
                "rationale": "Attempting to supersede the withdrawal.",
            },
        )
        assert resp.status_code == 409
        assert resp.json()["details"][0]["code"] == "CONSENT_WITHDRAWN"

    not_a_review_action = client.post(
        f"/v1/operator/batches/{batch_id}/review",
        json={
            "submission_id": sub_id,
            "action": "withdrawn",
            "reviewer": "operator_alpha",
            "rationale": "Withdrawing through the review endpoint.",
        },
    )
    assert not_a_review_action.status_code == 422
    assert not_a_review_action.json()["details"][0]["code"] == "INVALID_OPERATOR_INPUT"

    after = client.get(f"/v1/operator/batches/{batch_id}").json()
    target = next(s for s in after["submissions"] if s["submission_id"] == sub_id)
    assert target["review_status"] == "withdrawn"
    assert after["summary"]["withdrawn_count"] == 1
    assert after["summary"]["rejected_count"] == 0
    assert after["summary"]["quarantined_count"] == 0
    assert len(after["withdrawal_log"]) == 1


def test_operator_api_surfaces_corrupt_batch(test_operator_ws: Path) -> None:
    service = OperatorService.from_directory(test_operator_ws)
    app = create_app(operator_enabled=True, operator_service=service)
    client = TestClient(app)
    client.post("/v1/operator/batches/seed")
    (test_operator_ws / "batches" / "BATCH_CORRUPT.json").write_text("{ broken", encoding="utf-8")

    listing = client.get("/v1/operator/batches").json()
    assert listing["count"] == 2
    corrupt = next(b for b in listing["batches"] if b["batch_id"] == "BATCH_CORRUPT")
    assert corrupt["error"] is not None

    status = client.get("/v1/operator/status").json()
    assert status["unreadable_batches_count"] == 1

