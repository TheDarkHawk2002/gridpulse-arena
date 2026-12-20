from app.etl.pipeline import upsert_energy_df
from app.etl.smard_client import generate_fallback_energy


def test_health_endpoint(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "ok"
    assert body["energy_rows"] >= 700
    assert body["stock_rows"] >= 50
    assert body["prediction_rows"] > 0


def test_etl_upsert_is_idempotent(db_session):
    df = generate_fallback_energy(days=3)
    first = upsert_energy_df(db_session, df)
    second = upsert_energy_df(db_session, df)
    assert first == second == len(df)


def test_arena_compare_returns_scorecards_and_points(client):
    r = client.get("/api/arena/compare?hours=72")
    assert r.status_code == 200
    body = r.json()
    assert len(body["points"]) == 72
    assert len(body["future_24h"]) == 24
    assert body["key_predictions"]["next_peak_gw"] > 0
    assert len(body["scorecards"]) >= 5
    model_names = {c["model_name"] for c in body["scorecards"]}
    assert {"ml_ensemble", "ml_pytorch_mlp", "ml_hgb"}.issubset(model_names)
    # Scorecards must be sorted ascending by MAE
    maes = [c["mae_mwh"] for c in body["scorecards"]]
    assert maes == sorted(maes)


def test_prometheus_metrics_endpoint(client):
    r = client.get("/metrics")
    assert r.status_code == 200
    text = r.text
    assert "gridpulse_db_energy_rows" in text
    assert "gridpulse_ml_best_mae_mwh" in text


def test_anomalies_detected(client):
    r = client.get("/api/anomalies?limit=25")
    assert r.status_code == 200
    items = r.json()
    assert len(items) > 0
    types = {i["event_type"] for i in items}
    assert types.intersection({"Preisspitze", "Dunkelflaute", "Negativpreis"})


def test_stocks_impact_and_series(client):
    r = client.get("/api/stocks/impact")
    assert r.status_code == 200
    body = r.json()
    assert body["aligned_days"] > 0
    assert len(body["items"]) == 5
    assert "Keine Anlageberatung" in body["disclaimer"]

    rs = client.get("/api/stocks/series?ticker=RWE.DE")
    assert rs.status_code == 200
    assert len(rs.json()) > 5


def test_csv_upload_valid_and_invalid(client):
    csv_lines = ["idx,load_mwh"] + [f"{i},{50000 + (i % 24) * 400}" for i in range(36)]
    csv_bytes = "\n".join(csv_lines).encode("utf-8")
    r = client.post("/api/csv/analyze", files={"file": ("test.csv", csv_bytes, "text/csv")})
    assert r.status_code == 200
    body = r.json()
    assert body["rows_parsed"] == 36
    assert body["mae_ml_model"] >= 0

    bad = client.post("/api/csv/analyze", files={"file": ("bad.csv", b"a,b\nfoo,bar\n", "text/csv")})
    assert bad.status_code == 400
