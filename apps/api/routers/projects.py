"""FastAPI routers."""
from __future__ import annotations

import json

from fastapi import APIRouter, Depends, File, Form, HTTPException, UploadFile
from sqlalchemy.orm import Session

from apps.api.db.models import Project, Transaction
from apps.api.db.session import get_db
from apps.api.schemas import (
    ImportResponse,
    ProjectCreate,
    ProjectOut,
    TransactionOut,
    TransactionPatch,
    YearResultOut,
)
from apps.api.services import pipeline

router = APIRouter()


def _get_project(db: Session, project_id: int) -> Project:
    project = db.get(Project, project_id)
    if project is None:
        raise HTTPException(status_code=404, detail="проект не найден")
    return project


@router.post("/projects", response_model=ProjectOut, status_code=201)
def create_project(body: ProjectCreate, db: Session = Depends(get_db)) -> Project:
    project = Project(
        year=body.year,
        used_threshold_rub=body.used_threshold_rub,
        resident=body.resident,
    )
    db.add(project)
    db.commit()
    db.refresh(project)
    return project


@router.get("/projects", response_model=list[ProjectOut])
def list_projects(db: Session = Depends(get_db)) -> list[Project]:
    return db.query(Project).order_by(Project.created_at.desc()).all()


@router.get("/projects/{project_id}", response_model=ProjectOut)
def get_project(project_id: int, db: Session = Depends(get_db)) -> Project:
    return _get_project(db, project_id)


@router.post("/projects/{project_id}/imports", response_model=ImportResponse)
async def import_transactions(
    project_id: int,
    exchange: str = Form(...),
    file: UploadFile = File(...),
    use_live_rates: bool = Form(False),
    replace: bool = Form(False),
    db: Session = Depends(get_db),
) -> ImportResponse:
    project = _get_project(db, project_id)
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="пустой файл")
    try:
        imported, skipped, parsed = pipeline.import_csv(
            db, project, content, exchange, use_live_rates=use_live_rates, replace=replace
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    if imported == 0 and skipped == 0 and parsed > 0:
        raise HTTPException(
            status_code=422,
            detail="операции не сохранены — возможно, ошибка нормализации",
        )
    return ImportResponse(imported=imported, skipped_duplicates=skipped, parsed_rows=parsed)


@router.get("/projects/{project_id}/transactions", response_model=list[TransactionOut])
def get_transactions(project_id: int, db: Session = Depends(get_db)) -> list[Transaction]:
    _get_project(db, project_id)
    return pipeline.list_transactions(db, project_id)


@router.patch(
    "/projects/{project_id}/transactions/{tx_id}",
    response_model=TransactionOut,
)
def patch_transaction(
    project_id: int,
    tx_id: int,
    body: TransactionPatch,
    db: Session = Depends(get_db),
) -> Transaction:
    _get_project(db, project_id)
    row = db.get(Transaction, tx_id)
    if row is None or row.project_id != project_id:
        raise HTTPException(status_code=404, detail="операция не найдена")
    return pipeline.patch_transaction(
        db, row, type_=body.type, rub_value=body.rub_value
    )


@router.post("/projects/{project_id}/calculate", response_model=YearResultOut)
def calculate(project_id: int, db: Session = Depends(get_db)) -> YearResultOut:
    project = _get_project(db, project_id)
    try:
        record = pipeline.calculate_project(db, project)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    data = json.loads(record.payload_json)
    return YearResultOut(**data)


@router.get("/projects/{project_id}/result", response_model=YearResultOut)
def get_result(project_id: int, db: Session = Depends(get_db)) -> YearResultOut:
    _get_project(db, project_id)
    record = pipeline.get_latest_result(db, project_id)
    if record is None:
        raise HTTPException(status_code=404, detail="расчёт ещё не выполнялся")
    data = json.loads(record.payload_json)
    return YearResultOut(**data)


@router.get("/projects/{project_id}/report.pdf")
def report_pdf(project_id: int, db: Session = Depends(get_db)) -> None:
    _get_project(db, project_id)
    raise HTTPException(status_code=501, detail="PDF-отчёт будет в Фазе 4")


@router.get("/projects/{project_id}/declaration.xml")
def declaration_xml(project_id: int, db: Session = Depends(get_db)) -> None:
    _get_project(db, project_id)
    raise HTTPException(status_code=501, detail="XML 3-НДФЛ будет в Фазе 4")
