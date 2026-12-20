from app.agent.tools import tool_query_energy_summary


def test_agent_executes_all_readonly_tools_and_is_grounded(client, db_session):
    """AI-Eval: Verify tool trace completeness, schema validity, anti-hallucination, and disclaimer."""
    expected_energy = tool_query_energy_summary(db_session, hours=168)

    r = client.post(
        "/api/agent/analyze",
        json={"question": "Vergleiche die Prognosemodelle und bewerte den Einfluss auf RWE und BASF."},
    )
    assert r.status_code == 200
    report = r.json()

    # 1. All 4 read-only tools must have been traced in order
    tool_names = [step["tool_name"] for step in report["tool_trace"]]
    assert tool_names == [
        "query_energy_summary",
        "get_anomalies",
        "compare_models",
        "get_stock_event_impact",
    ]
    assert all(step["duration_ms"] >= 1 for step in report["tool_trace"])

    # 2. Grounding / Anti-Hallucination check: exact DB price metric appears in summary
    assert str(expected_energy["avg_price_eur_mwh"]) in report["summary"]

    # 3. Stock impact guesses cover all 5 tracked equities with calibrated enums
    assert len(report["stock_impact_guesses"]) == 5
    for g in report["stock_impact_guesses"]:
        assert g["direction"] in {"leicht positiv", "neutral", "leicht negativ"}
        assert g["confidence"] in {"niedrig", "mittel"}
        assert len(g["rationale"]) > 20

    # 4. Mandatory legal disclaimer present
    assert "Keine Anlageberatung" in report["disclaimer"]
