"""Production Data-Quality, Model-Drift & Signal Audit Monitor (REMIT/Trading-Desk style)."""

from __future__ import annotations

from datetime import datetime, timezone

import numpy as np
import pandas as pd
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models import AgentRun, EnergyHourly, ModelPrediction
from app.schemas import AuditLogItem, OpsStatusResponse


def compute_ops_status(db: Session) -> OpsStatusResponse:
    """Inspect feed freshness, hourly completeness, model drift, and recent audit log."""
    energy_rows = db.execute(select(EnergyHourly).order_by(EnergyHourly.ts_utc.asc())).scalars().all()
    now_utc = datetime.now(timezone.utc)

    if not energy_rows:
        return OpsStatusResponse(
            feed_status="offline",
            freshness_hours=999.0,
            missing_hours_pct=100.0,
            total_energy_hours=0,
            drift_status="unbekannt",
            drift_ratio=1.0,
            recent_7d_mae_gw=0.0,
            baseline_mae_gw=0.0,
            audit_log_total=0,
            audit_log=[],
        )

    timestamps = [
        (r.ts_utc.replace(tzinfo=timezone.utc) if r.ts_utc.tzinfo is None else r.ts_utc)
        for r in energy_rows
    ]
    latest_ts = max(timestamps)
    earliest_ts = min(timestamps)
    freshness_hours = max(0.0, round((now_utc - latest_ts).total_seconds() / 3600.0, 1))

    expected_hours = max(1, int((latest_ts - earliest_ts).total_seconds() / 3600.0) + 1)
    missing_pct = max(0.0, round((1.0 - len(set(timestamps)) / expected_hours) * 100.0, 2))

    if freshness_hours <= 36.0 and missing_pct <= 2.0:
        feed_status = "healthy"
    elif freshness_hours <= 72.0 and missing_pct <= 10.0:
        feed_status = "verzoegert"
    else:
        feed_status = "kritisch"

    # Model drift: compare last 72h MAE vs full test-window MAE for best custom model (ml_pytorch_mlp / ml_ensemble)
    preds = (
        db.execute(
            select(ModelPrediction)
            .where(ModelPrediction.model_name.in_(["ml_pytorch_mlp", "ml_ensemble", "ml_hgb"]))
            .order_by(ModelPrediction.ts_utc.asc())
        )
        .scalars()
        .all()
    )
    best_model = "ml_pytorch_mlp"
    sub = [p for p in preds if p.model_name == best_model and p.abs_error_mwh is not None]
    if not sub:
        sub = [p for p in preds if p.abs_error_mwh is not None]

    if len(sub) >= 48:
        errs = np.array([float(p.abs_error_mwh) for p in sub], dtype=float)
        baseline_mae = float(np.mean(errs))
        recent_mae = float(np.mean(errs[-72:]))
        drift_ratio = round(recent_mae / baseline_mae, 2) if baseline_mae > 1e-6 else 1.0
        if drift_ratio <= 1.25:
            drift_status = "stabil"
        elif drift_ratio <= 1.50:
            drift_status = "erhoeht"
        else:
            drift_status = "retraining_empfohlen"
    else:
        baseline_mae = 0.0
        recent_mae = 0.0
        drift_ratio = 1.0
        drift_status = "stabil"

    total_runs = db.execute(select(func.count(AgentRun.id))).scalar_one()
    runs = (
        db.execute(select(AgentRun).order_by(AgentRun.created_at.desc()).limit(6))
        .scalars()
        .all()
    )
    audit_log = [
        AuditLogItem(
            id=r.id,
            created_at=r.created_at.replace(tzinfo=timezone.utc) if r.created_at.tzinfo is None else r.created_at,
            mode=r.mode,
            latency_ms=r.latency_ms,
            estimated_cost_usd=r.estimated_cost_usd,
            question_preview=(r.question[:72] + "...") if len(r.question) > 72 else r.question,
        )
        for r in runs
    ]

    # Touch pandas cleanly only if needed (kept lean)
    _ = pd.Timestamp(latest_ts)

    return OpsStatusResponse(
        feed_status=feed_status,
        freshness_hours=freshness_hours,
        missing_hours_pct=missing_pct,
        total_energy_hours=len(energy_rows),
        drift_status=drift_status,
        drift_ratio=drift_ratio,
        recent_7d_mae_gw=round(recent_mae / 1000.0, 2),
        baseline_mae_gw=round(baseline_mae / 1000.0, 2),
        audit_log_total=int(total_runs),
        audit_log=audit_log,
    )
