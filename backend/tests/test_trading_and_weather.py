def test_bess_trading_simulator_physics_and_fees(client):
    r0 = client.get("/api/trading/bess?capacity_mwh=20&power_mw=10&fee_eur_mwh=0")
    assert r0.status_code == 200
    body0 = r0.json()
    assert body0["days_simulated"] > 5
    assert len(body0["scorecards"]) == 3
    by_id = {s["strategy_id"]: s for s in body0["scorecards"]}

    # Perfect foresight must be >= ML Bot P&L
    assert by_id["perfect_foresight"]["total_pnl_eur"] >= by_id["ml_bot"]["total_pnl_eur"]
    assert by_id["perfect_foresight"]["capture_rate_pct"] == 100.0

    # Higher trading fees must not increase perfect-foresight P&L
    r5 = client.get("/api/trading/bess?capacity_mwh=20&power_mw=10&fee_eur_mwh=5")
    assert r5.status_code == 200
    by_id5 = {s["strategy_id"]: s for s in r5.json()["scorecards"]}
    assert by_id5["perfect_foresight"]["total_pnl_eur"] <= by_id["perfect_foresight"]["total_pnl_eur"]
    assert body0["walk_forward"] is True
    assert "var_95_eur" in by_id["ml_bot"]
    assert "cvar_95_eur" in by_id["ml_bot"]


def test_weather_ablation_endpoint(client):
    r = client.get("/api/weather/ablation")
    assert r.status_code == 200
    body = r.json()
    assert body["samples"] > 0
    assert body["mae_without_weather_gw"] > 0
    assert body["mae_with_weather_gw"] > 0


def test_ops_status_data_quality_and_drift(client):
    r = client.get("/api/ops/status")
    assert r.status_code == 200
    body = r.json()
    assert body["feed_status"] in {"healthy", "verzoegert", "kritisch"}
    assert body["drift_status"] in {"stabil", "erhoeht", "retraining_empfohlen"}
    assert body["total_energy_hours"] > 0
