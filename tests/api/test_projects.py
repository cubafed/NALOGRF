"""Integration tests for FastAPI layer."""
from __future__ import annotations

from tests.api.conftest import BINANCE_SAMPLE


def test_health(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json()["status"] == "ok"


def test_create_and_list_projects(client):
    resp = client.post(
        "/projects",
        json={"year": 2025, "used_threshold_rub": "0", "resident": True},
    )
    assert resp.status_code == 201
    project = resp.json()
    assert project["year"] == 2025

    resp = client.get("/projects")
    assert resp.status_code == 200
    assert len(resp.json()) >= 1


def test_import_calculate_result_flow(client):
    resp = client.post("/projects", json={"year": 2025, "used_threshold_rub": "0"})
    project_id = resp.json()["id"]

    resp = client.post(
        f"/projects/{project_id}/imports",
        data={"exchange": "binance"},
        files={"file": ("history.csv", BINANCE_SAMPLE, "text/csv")},
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["imported"] >= 1

    resp = client.get(f"/projects/{project_id}/transactions")
    assert resp.status_code == 200
    txs = resp.json()
    assert len(txs) >= 1

    resp = client.post(f"/projects/{project_id}/calculate")
    assert resp.status_code == 200
    result = resp.json()
    assert "tax_rub" in result
    assert "tax_base_rub" in result

    resp = client.get(f"/projects/{project_id}/result")
    assert resp.status_code == 200
    assert resp.json()["tax_rub"] == result["tax_rub"]


def test_import_dedup_on_reimport(client):
    resp = client.post("/projects", json={"year": 2025})
    project_id = resp.json()["id"]

    for _ in range(2):
        resp = client.post(
            f"/projects/{project_id}/imports",
            data={"exchange": "binance"},
            files={"file": ("history.csv", BINANCE_SAMPLE, "text/csv")},
        )
        assert resp.status_code == 200

    second = resp.json()
    assert second["skipped_duplicates"] >= 1


def test_patch_transaction(client):
    resp = client.post("/projects", json={"year": 2025})
    project_id = resp.json()["id"]
    client.post(
        f"/projects/{project_id}/imports",
        data={"exchange": "binance"},
        files={"file": ("history.csv", BINANCE_SAMPLE, "text/csv")},
    )
    txs = client.get(f"/projects/{project_id}/transactions").json()
    tx_id = txs[0]["id"]

    resp = client.patch(
        f"/projects/{project_id}/transactions/{tx_id}",
        json={"type": "TRANSFER", "rub_value": "0"},
    )
    assert resp.status_code == 200
    assert resp.json()["type"] == "TRANSFER"


def test_report_pdf_not_implemented(client):
    resp = client.post("/projects", json={"year": 2025})
    project_id = resp.json()["id"]
    resp = client.get(f"/projects/{project_id}/report.pdf")
    assert resp.status_code == 501


def test_result_before_calculate_404(client):
    resp = client.post("/projects", json={"year": 2025})
    project_id = resp.json()["id"]
    resp = client.get(f"/projects/{project_id}/result")
    assert resp.status_code == 404


def test_create_project_unsupported_year(client):
    resp = client.post("/projects", json={"year": 2026})
    assert resp.status_code == 422


def test_calculate_unsupported_year_returns_400_not_500(client):
    from apps.api.db.models import Project as P
    from apps.api.db.session import SessionLocal

    session = SessionLocal()
    try:
        p = P(year=2026, used_threshold_rub="0", resident=True)
        session.add(p)
        session.commit()
        session.refresh(p)
        bad_id = p.id
    finally:
        session.close()

    resp = client.post(f"/projects/{bad_id}/calculate")
    assert resp.status_code == 400
    assert "2026" in resp.json()["detail"]
