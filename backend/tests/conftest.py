import os

from fastapi.testclient import TestClient
import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db import Base, get_db
from app.etl.pipeline import upsert_energy_df, upsert_stock_df
from app.etl.smard_client import generate_fallback_energy
from app.etl.stocks_client import generate_fallback_stocks
from app.main import app
from app.ml.anomalies import detect_and_store_anomalies
from app.ml.forecasting import train_and_evaluate_models


@pytest.fixture(scope="module")
def db_session():
    engine = create_engine(
        "sqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
        use_insertmanyvalues=False,
        future=True,
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False)
    session = TestingSession()

    upsert_energy_df(session, generate_fallback_energy(days=35))
    upsert_stock_df(session, generate_fallback_stocks(days=45))
    detect_and_store_anomalies(session)
    train_and_evaluate_models(session)

    yield session
    session.close()


@pytest.fixture(scope="module")
def client(db_session):
    def override_get_db():
        try:
            yield db_session
        finally:
            pass

    os.environ["TESTING"] = "1"
    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()
