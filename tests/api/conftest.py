"""API test fixtures."""
from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from apps.api.db.models import Base
from apps.api.db.session import get_db
from apps.api.main import app

BINANCE_SAMPLE = b"""UTC_Time,Account,Operation,Coin,Change,Remark
2025-01-10 12:00:00,Spot,Buy,BTC,0.5,
2025-01-11 15:30:00,Spot,Sell,ETH,-2,
2025-01-12 09:00:00,Spot,Staking Rewards,ETH,0.01,
"""


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_path = tmp_path / "test.db"
    engine = create_engine(
        f"sqlite:///{db_path}",
        connect_args={"check_same_thread": False},
    )
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    Base.metadata.create_all(bind=engine)

    def override_get_db():
        db = TestingSession()
        try:
            yield db
        finally:
            db.close()

    monkeypatch.setattr("apps.api.db.session.engine", engine)
    monkeypatch.setattr("apps.api.db.session.SessionLocal", TestingSession)

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
