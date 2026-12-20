# GridPulse Arena

[![GridPulse Arena CI](https://github.com/TheDarkHawk2002/gridpulse-arena/actions/workflows/ci.yml/badge.svg)](https://github.com/TheDarkHawk2002/gridpulse-arena/actions/workflows/ci.yml)

**Full-Stack Data-, ML-, Energy-Trading- & KI-Agenten-Plattform auf echten deutschen Live-Energiedaten (SMARD + Open-Meteo) mit HiGHS-LP Batteriespeicher-Arbitrage, 24h-Zukunftsprognose und ehrlicher Energie-zu-Aktien-Event-Study.**

Mit einem einzigen Befehl (`docker compose up --build`) starten drei isolierte Container (**PostgreSQL 16**, **FastAPI + PyTorch/HiGHS-Backend**, **React + TypeScript Frontend**), ziehen automatisch echte stündliche deutsche Stromdaten von der Bundesnetzagentur (**SMARD API**), Live-Wetterdaten (**Open-Meteo**) sowie historische Kurse von 5 deutschen Energie-/Industrie-Aktien (**RWE, E.ON, Nordex, SMA Solar, BASF**) und stellen sie interaktiv gegenüber.

![GridPulse Arena Live-Walkthrough](docs/screenshots/gridpulse_demo.gif)

---

## Was die Anwendung zeigt

### 1. Prognose-Arena, Live-Strommix & EPEX-Preis-Heatmap (`Mo–So × 24h`)
Chronologischer 75/25-Split über **6 Monate Live-SMARD-Historie (~4.360 Stunden)** + **strikte Vortags-Wetterprognosen (`previous_day1`, 24–48h Vorlauf über 4 DE-Regionen: Essen 35 %, München 25 %, Hamburg 20 %, Berlin 20 %)** + **feiertags- & brückentagsbewusste Baseline** (Sonntags-Anker + DST-sichere `Europe/Berlin`-Lokalzeit) gegen die **echte offizielle SMARD-Verbrauchsprognose (Filter 411)**:
- **Live 6-Monats-DB (`n = 1.079` OOS-Stunden):** **Wide & Deep PyTorch ResNet** erreicht **`2,61 %` MAPE (`1,57 GW` MAE, `R² 0,955`)** vs. SMARD `3,89 %` (`2,39 GW`).
- **Strenger 12-Monats Rolling-Walk-Forward (`scripts/validate_model_rigorous.py`, `n = 7.744` OOS-Stunden über 11 Monate, striktes D-1-Wetter):** **`3,23 %` MAPE (`1,68 GW` MAE, `R² 0,937`)** vs. SMARD `4,00 %` (`2,09 GW`, `R² 0,911`) — **Diebold-Mariano `DM = -5,55, p < 0,0001`** (hochsignifikant); Feiertage/Brückentage durch Sonntags-Anker von `6,50 %` auf `5,86 %` gedrückt (auf Augenhöhe mit SMARD `5,83 %`); Split-Conformal-90%-Band erreicht `88,0 %` empirische Coverage.
- **Automatische Hardware-Beschleunigung:** `CUDA → AMD/Windows DirectML → Apple MPS → CPU` (inkl. Benchmark [`scripts/train_gpu_residual.py`](scripts/train_gpu_residual.py)). Zusätzlich zeigt der Tab eine **+24h-Zukunftsprognose mit Conformal-90%-Korridor**, den **Live-Strommix** sowie eine visuelle **EPEX-Preis-Heatmap (Wochentag × 00–23 Uhr MEZ)**.

![Key Predictions und 24h-Prognose](docs/screenshots/01b_prognose_arena_header.png)
![Modell-Ranking und Strompreis](docs/screenshots/01_prognose_arena.png)

### 2. Energy Trading Desk: HiGHS-LP Batteriespeicher-Arbitrage (BESS) & Open-Meteo Wetter-Ablation
Optimiert einen **10 MW / 20 MWh LFP-Batteriespeicher** mathematisch exakt via **Linear Programming (`scipy.optimize.linprog` / HiGHS)** unter realen physikalischen Grenzen (`SoC 10–90 %`, symmetrischer Wirkungsgrad $\eta = \sqrt{0{,}88}$, `8 €/MWh` LFP-Degradation, einstellbare Gebühren, max. `1,5` Zyklen/Tag & End-of-Day-SoC-Neutralität) in einem **Expanding Walk-Forward Backtest** ohne Look-Ahead:
- **ML-Prognose + HiGHS LP-Bot (77 echte EPEX-Tage):** **+90.828 € Netto-P&L** (`43,1 k€/MW/Jahr` · `Brutto 110.121 € − Fee 6.717 € − LFP 12.576 €`) · **69,8 % Capture Rate** · **VaR 95 %: -83,33 €** · **98,3 Zyklen** (vs. Regel-Bot `30,8 k€/MW/Jahr`, `49,9 %` Capture, `115,5` Zyklen)
- **Interaktive Desk-Tools:** Live-Umschalter für Speicher (`10/20/40 MWh`), Gebühr (`0/2/5 €`), LFP-Degradation (`0/8/12 €`) & Zyklen-Cap (`1.0/1.5/2.0/Tag`) + **Sortino/Sharpe (365T)** + **1-Klick CSV-Export** des 24h-LP-Fahrplans.
- **Fester Zeitplan-Bot (77 Tage, identische LP-Physik):** **+65.006,71 € P&L** (`30,8 k€/MW/Jahr`) · 49,9 % Capture Rate · VaR 95 %: -371,15 € · Max DD: -861,91 € · 115,5 Zyklen
- **24h HiGHS LP-Dispatch & Ladezustand (SoC %):** Synchronisierter Stunden-Chart zeigt Laden im Preistal, Entladen im Abendpeak und Rückkehr auf den Start-SoC.
- **Open-Meteo Live-Wetter-Ablation:** Live-A/B-Check im UI (`Temp`, `Wind 100m`, `Solar`, `Residuallast`), der ehrlich zeigt, ob ein einzelner Wetter-Punkt im aktuellen Zeitraum den HGB-Fehler senkt – während das 4-Regionen D-1-Wetter im PyTorch ResNet den 12M-Walk-Forward deutlich verbessert (`3,23 %` vs. SMARD `4,00 %`).

![Trading Desk BESS HiGHS LP und 24h Dispatch](docs/screenshots/08_trading_desk_bess.png)
![Strategie-Scorecards und Open-Meteo Wetter-Ablation](docs/screenshots/08b_trading_desk_scorecards.png)

### 3. Energie-zu-Aktien Impact-Monitor & ehrlicher Backtest
Verknüpft tägliche Strompreise und Erneuerbaren-Anteile per SQL-Join mit realen Kursdaten (`RWE.DE`, `EOAN.DE`, `NDX1.DE`, `S92.DE`, `BAS.DE`) und prüft statistisch die T+1- und T+3-Reaktionen nach Strompreis-Spitzen und Dunkelflauten – inklusive ehrlicher Backtest-Trefferquote (`45,2 %` über 85 Handelstage: kurzfristig dominiert Marktrauschen, kein Finanz-Hype).

![Aktien-Impact und Backtest](docs/screenshots/02_aktien_impact.png)

### 4. KI-Analyse-Agent mit 4 Read-Only SQL-Tools & Live Tool-Trace
Der KI-Agent rät keine Zahlen, sondern führt vier geprüfte Read-Only-Tools gegen PostgreSQL aus (`query_energy_summary`, `get_anomalies`, `compare_models`, `get_stock_event_impact`), liefert ein Pydantic-validiertes JSON (`AgentReport`), protokolliert jeden Lauf im PostgreSQL-`JSONB`-Audit-Log und zeigt rechts jeden Tool-Aufruf mit Latenz & Ergebnis-Vorschau. Läuft kostenlos im deterministischen `local_tool_agent`-Modus oder optional mit `OPENAI_API_KEY`.

![KI-Agent Bericht](docs/screenshots/03a_ki_agent_report.png)
![KI-Agent Guesses und Tool-Trace](docs/screenshots/03b_ki_agent_guesses_trace.png)

### 5. Betrieb, Model-Drift, Audit-Log, CSV-Demo, Swagger & Prometheus `/metrics`
Live-Überwachung von **SMARD Feed-Freshness**, **Daten-Vollständigkeit (`100 %`)**, **72h-vs-Baseline Model-Drift**, **REMIT-Style PostgreSQL Audit-Log**, **Anomalie-Explorer**, **1-Klick-CSV-Upload**, OpenAPI/Swagger (`/docs`) sowie Live-Observability-Metriken im Prometheus-Format (`/metrics`).

![Betrieb, Drift, CSV-Demo und 7 ADRs](docs/screenshots/09_ops_drift_audit.png)
![Anomalie-Explorer](docs/screenshots/04_anomalie_explorer.png)
![FastAPI Swagger UI](docs/screenshots/06_fastapi_swagger.png)
![Prometheus Metrics](docs/screenshots/07_prometheus_metrics.png)

---

## Tech-Stack & Architektur

- **Infrastruktur, Security & Orchestrierung:** Docker (Non-Root `appuser` UID 1000, Nginx Security Headers + Gzip + immutable Asset-Cache), Docker Compose (Healthchecks, Multi-Stage-Builds), **Kubernetes-Manifeste (`k8s/` inkl. Pod/Container `securityContext`)**, GitHub Actions CI (Node 24 Actions)
- **Observability, Tracing & Data Quality:** **Prometheus `/metrics`** (HTTP, DB, ML-Best-MAE, Feed-Freshness, Drift-Ratio, Agent-Latenz), **`X-Request-ID` Correlation-Tracing** + zentraler Exception-Handler, `/api/ops/status` & `monitoring/prometheus.yml`
- **Datenbank:** PostgreSQL 16 (normalisiertes Schema, idempotente Bulk-`UPSERT`s, zusammengesetzte Query-Indizes, `JSONB` Audit-Log, SQL-Views in `sql/001_schema.sql`)
- **Backend, ML, Optimization & Deep Learning:** Python 3.11, FastAPI (modulare `APIRouter`: `ops`, `arena`, `trading`, 2-MB CSV-Upload-Limit `HTTP 413`, Sync-Cooldown `HTTP 429`), Pydantic v2, SQLAlchemy 2.0, **PyTorch (`DeepResidualGridNet`)**, **SciPy HiGHS LP (`bess_lp.py`)**, `scikit-learn`, `pandas`, `NumPy`, `httpx`, `yfinance`
- **KI-Engineering:** Read-Only Tool-Calling, Structured Outputs, Kosten-/Latenz-Tracking, automatisierte Anti-Halluzinations-Evals (`backend/tests/test_agent_evals.py`), `AGENTS.md`
- **Frontend & Barrierefreiheit:** React 18, TypeScript, Vite (`manualChunks` Code-Splitting, 0 Build-Warnungen), Tailwind CSS, Recharts, 8 modulare Komponenten, semantische `ARIA`-Tablist-Navigation, direkte 1-Zeilen-Modell-Limitationen in Prognose & Trading Desk, Nginx
- **Qualitätssicherung & Hardening:** **22 `pytest`-Tests** (inkl. Bulk-UPSERT, `BoundedLRUCache`, `X-Request-ID`, `HTTP 413` CSV-Limit, `X-Process-Time-Ms`, Wide-&-Deep-ResNet, HiGHS-LP-Physik, DE-Feiertage, `/metrics`, Drift & KI-Evals), **5 Playwright E2E-Browser-Tests (`e2e/`)**, konfigurierbares CORS, `ruff` Linter, TypeScript Strict Check
- **Architektur-Entscheidungen:** 7 ADRs in [`docs/decisions/`](docs/decisions/)

---

## Schnellstart (1 Befehl)

```bash
git clone https://github.com/TheDarkHawk2002/gridpulse-arena.git
cd gridpulse-arena
docker compose up --build
```

Danach im Browser öffnen:
- **Web-App:** http://localhost:5173
- **Swagger / OpenAPI:** http://localhost:8000/docs
- **Prometheus Metrics:** http://localhost:8000/metrics

*(Optional: Für Live-LLM-Synthese `.env.example` nach `.env` kopieren und `OPENAI_API_KEY` setzen. Ohne Key läuft der kostenlose `local_tool_agent`-Modus mit exakt denselben SQL-Tools.)*

---

## Tests, KI-Evals, E2E & Linting ausführen

```bash
docker exec gridpulse-backend ruff check app tests
docker exec gridpulse-backend python -m pytest tests -v
cd e2e && npm install && npx playwright test
```

## Tägliche automatische Live-Evaluation (Prognose vs. Realität)

Ein leichtgewichtiger Tages-Job (`backend/app/daily_tracker.py`) läuft **1× täglich** automatisch über GitHub Actions ([`.github/workflows/daily-eval.yml`](.github/workflows/daily-eval.yml)) – oder optional lokal über die Windows-Aufgabenplanung (`scripts/install_daily_task.ps1`):
- Vergleicht die gespeicherte 24h-Prognose von gestern gegen die neu eingetroffenen echten SMARD-Werte (`410`) und die offizielle SMARD-Prognose (`411`).
- Speichert pro Tag nur **eine kompakte Zeile** in [`data/daily_eval_log.csv`](data/daily_eval_log.csv) (~90 Bytes/Tag, < 35 KB/Jahr) und eine selbstbereinigende `data/daily_history.sqlite` (~20 KB, `VACUUM` + 60-Tage-Retention).
- Beendet sich danach sofort wieder (**0 % Hintergrundlast**).

## Kubernetes-Manifeste anwenden (optional)

```bash
kubectl apply -f k8s/
```

---

## Modell-Limitationen & Hinweis

- **Lastprognose:** Keine privaten Industrie-/Werks-Fahrpläne · bisher 1 Jahr validiert (kein 2022-Energiekrise-Schock) · 88 % Conformal-Band-Coverage · März/Okt leicht schwächer.
- **BESS Trading Desk:** Nur Day-Ahead-Stundenmarkt (kein 15-Min-Intraday / FCR) · Price-Taker ohne Slippage.
- **Allgemein:** Alle Aktien-Analysen, BESS-Simulationen und KI-Impact-Einschätzungen dienen ausschließlich Forschungs- und Demonstrationszwecken (**keine Anlageberatung**).
