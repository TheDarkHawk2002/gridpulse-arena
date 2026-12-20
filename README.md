# GridPulse Arena

[![GridPulse Arena CI](https://github.com/TheDarkHawk2002/gridpulse-arena/actions/workflows/ci.yml/badge.svg)](https://github.com/TheDarkHawk2002/gridpulse-arena/actions/workflows/ci.yml)

**Full-Stack Data-, ML- & KI-Agenten-Plattform auf echten deutschen Energiedaten (SMARD) + 24h-Zukunftsprognose + ehrlichem Energie-zu-Aktien-Impact-Backtest.**

Mit einem einzigen Befehl (`docker compose up --build`) starten drei isolierte Container (**PostgreSQL 16**, **FastAPI + ML/Agent-Backend**, **React + TypeScript Frontend**), ziehen automatisch echte stündliche deutsche Stromdaten von der Bundesnetzagentur (**SMARD API**) sowie historische Aktienkurse von 5 deutschen Energie-/Industrie-Aktien (**RWE, E.ON, Nordex, SMA Solar, BASF**) und stellen sie interaktiv gegenüber.

---

## Was die Anwendung zeigt

### 1. Prognose-Arena & +24h-Zukunftsprognose (SMARD vs. PyTorch & Ensemble)
Chronologischer 75/25-Split ohne Data Leakage (19 kausale Lag-, Trend- & Kalender-Features) gegen die **echte offizielle SMARD-Verbrauchsprognose (Filter 411)**: Unser **PyTorch Residual-Netz (`GridLoadMLP`)** erreicht ohne Wetterdaten `3,24 %` MAPE (`R² 0,934`) und liegt damit fast auf Augenhöhe mit der offiziellen Netzbetreiber-Prognose (`2,86 %` MAPE, `R² 0,948`). Zusätzlich berechnet die App eine **+24h-Zukunftsprognose mit 90%-Konfidenzband** und hebt die wichtigsten **Key Predictions** (Peak-Last, Tiefstlast, Preisspitzen-Risiko) direkt hervor.

![Key Predictions und 24h-Prognose](docs/screenshots/01b_prognose_arena_header.png)
![Modell-Ranking und Strompreis](docs/screenshots/01_prognose_arena.png)

### 2. Energy Trading Desk: Batteriespeicher-Arbitrage (BESS) & Open-Meteo Wetter-Ablation
Simuliert einen **10 MW / 20 MWh Batteriespeicher** (88 % Wirkungsgrad, SoC 10–90 %, einstellbare Handelsgebühren & Speicherkapazität) auf echten SMARD Day-Ahead-Preisen: Unser Leak-Free **ML-Prognose-Bot** erzielt **93,5 % Capture Rate** (27.045 € P&L vs. 24.247 € beim starren Regel-Bot) inkl. **Sharpe Ratio** und **Max Drawdown**. Zusätzlich bindet der Tab kostenlose **Open-Meteo Live-Wetterdaten** (Temperatur, Wind in 100 m Höhe, Solarstrahlung) für die **Residuallast** und eine ehrliche Ablation (*Ohne Wetter vs. Mit Wetter: +4,11 %*) ein.

![Trading Desk BESS und Wetter-Ablation](docs/screenshots/08_trading_desk_bess.png)

### 3. Energie-zu-Aktien Impact-Monitor & ehrlicher Backtest
Verknüpft tägliche Strompreise und Erneuerbaren-Anteile per SQL-Join mit realen Kursdaten (`RWE.DE`, `EOAN.DE`, `NDX1.DE`, `S92.DE`, `BAS.DE`) und prüft statistisch die T+1- und T+3-Reaktionen nach Strompreis-Spitzen und Dunkelflauten – inklusive ehrlicher Backtest-Trefferquote statt Finanz-Hype.

![Aktien-Impact und Backtest](docs/screenshots/02_aktien_impact.png)

### 3. KI-Analyse-Agent mit Read-Only SQL-Tools & Live Tool-Trace
Der KI-Agent rät keine Zahlen, sondern führt vier geprüfte Read-Only-Tools aus (`query_energy_summary`, `get_anomalies`, `compare_models`, `get_stock_event_impact`), liefert ein Pydantic-validiertes JSON (`AgentReport`) und zeigt rechts im „Röntgenblick“-Panel jeden Tool-Aufruf mit Laufzeit und Ergebnis-Vorschau. Läuft optional mit `OPENAI_API_KEY` oder kostenlos im deterministischen `local_tool_agent`-Modus.

![KI-Agent Bericht](docs/screenshots/03a_ki_agent_report.png)
![KI-Agent Guesses und Tool-Trace](docs/screenshots/03b_ki_agent_guesses_trace.png)

### 4. Anomalie-Explorer, CSV-Live-Test, Swagger API & Prometheus `/metrics`
Automatische Erkennung von **Preisspitzen**, **Dunkelflauten** und **Negativpreisen**, ein 1-Klick-CSV-Upload zum Testen eigener Zeitreihen, OpenAPI/Swagger unter `/docs` sowie Live-Observability-Metriken im Prometheus-Format unter `/metrics`.

![Anomalie-Explorer](docs/screenshots/04_anomalie_explorer.png)
![CSV-Demo und Architektur](docs/screenshots/05_csv_demo_architektur.png)
![FastAPI Swagger UI](docs/screenshots/06_fastapi_swagger.png)
![Prometheus Metrics](docs/screenshots/07_prometheus_metrics.png)

---

## Tech-Stack & Architektur

- **Infrastruktur & Orchestrierung:** Docker, Docker Compose (Healthchecks, Multi-Stage-Builds), **Kubernetes-Manifeste (`k8s/`)**, GitHub Actions CI
- **Observability:** **Prometheus `/metrics`** (HTTP-Zähler/Latenzen, DB-Gauges, ML-Best-MAE, AI-Agent-Latenz) + `monitoring/prometheus.yml`
- **Datenbank:** PostgreSQL 16 (normalisiertes Schema, idempotente `UPSERT`s, `JSONB`, SQL-Views in `sql/001_schema.sql`)
- **Backend, ML & Deep Learning:** Python 3.11, FastAPI, Pydantic v2, SQLAlchemy 2.0, **PyTorch (`GridLoadMLP`)**, `scikit-learn`, `pandas`, `NumPy`, `httpx`, `yfinance`
- **KI-Engineering:** Read-Only Tool-Calling, Structured Outputs, Kosten-/Latenz-Tracking, automatisierte Anti-Halluzinations-Evals (`backend/tests/test_agent_evals.py`), `AGENTS.md`
- **Frontend:** React 18, TypeScript, Vite, Tailwind CSS, Recharts, Nginx
- **Qualitätssicherung:** `pytest` (8 Tests inkl. PyTorch, `/metrics` & AI-Evals), **Playwright E2E-Browser-Tests (`e2e/`)**, `ruff` Linter, TypeScript Strict Check
- **Architektur-Entscheidungen:** 6 kurze ADRs in [`docs/decisions/`](docs/decisions/)

---

## Schnellstart (1 Befehl)

```bash
git clone <repo-url>
cd gridpulse-arena
docker compose up --build
```

Danach im Browser öffnen:
- **Web-App:** http://localhost:5173
- **Swagger / OpenAPI:** http://localhost:8000/docs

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

## Hinweis

Alle Aktien-Analysen und KI-Impact-Einschätzungen dienen ausschließlich Forschungs- und Demonstrationszwecken (**keine Anlageberatung**).
