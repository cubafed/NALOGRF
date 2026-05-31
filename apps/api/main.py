"""FastAPI application entrypoint."""
from __future__ import annotations

import sys
from pathlib import Path

# tax_core lives in packages/; apps/ lives at repo root — ensure both importable.
_ROOT = Path(__file__).resolve().parents[2]
for _p in (_ROOT, _ROOT / "packages"):
    _s = str(_p)
    if _s not in sys.path:
        sys.path.insert(0, _s)

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from apps.api.config import CORS_ORIGINS
from apps.api.db.session import init_db
from apps.api.routers.projects import router


@asynccontextmanager
async def lifespan(_app: FastAPI):
    init_db()
    yield


app = FastAPI(
    title="NALOGRF API",
    description="Калькулятор НДФЛ по операциям с криптовалютой (РФ)",
    version="0.2.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in CORS_ORIGINS if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(router)

_FIXTURES_DIR = _ROOT / "tests" / "fixtures"
if _FIXTURES_DIR.is_dir():
    app.mount("/fixtures", StaticFiles(directory=_FIXTURES_DIR), name="fixtures")


@app.get("/download/sample-binance-2025.csv")
def download_sample_csv() -> FileResponse:
    path = _FIXTURES_DIR / "sample_binance_2025.csv"
    return FileResponse(
        path,
        media_type="text/csv",
        filename="sample_binance_2025.csv",
    )


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
