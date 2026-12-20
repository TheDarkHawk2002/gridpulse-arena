from app.daily_tracker import run_daily_cycle
from app.etl.smard_client import generate_fallback_energy


def test_daily_tracker_writes_compact_csv_and_sqlite(tmp_path):
    df = generate_fallback_energy(days=25)
    # Day 1: bootstrap holdout + save pending 24h forecast
    res1 = run_daily_cycle(data_dir=tmp_path, energy_df=df.iloc[:-24])
    assert res1["hours_matched"] == 24
    assert res1["eval_mode"] == "holdout_24h_bootstrap"
    assert res1["sqlite_kb"] < 200.0
    assert (tmp_path / "daily_eval_log.csv").exists()

    # Day 2: new actuals arrive -> true live out-of-sample comparison against saved forecast
    res2 = run_daily_cycle(data_dir=tmp_path, energy_df=df)
    assert res2["eval_mode"] == "live_out_of_sample"
    assert res2["hours_matched"] == 24
    assert res2["our_mae_gw"] >= 0
    assert res2["csv_kb"] < 10.0
