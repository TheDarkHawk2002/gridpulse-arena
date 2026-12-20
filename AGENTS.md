# AGENTS.md — Entwicklungs- & KI-Arbeitsrichtlinien fuer GridPulse Arena

Diese Datei definiert klare Leitplanken fuer KI-gestuetzte Entwicklung (Agentic Coding) und Code-Reviews in diesem Repository.

## Architektur-Grenzen
- **Deterministische Berechnung vs. KI-Agent:** Zeitreihen-Prognosen, Korrelationen und Backtests laufen **ausschliesslich deterministisch** in Python/SQL (`backend/app/ml/`). Der KI-Agent (`backend/app/agent/`) darf niemals Zahlen raten, sondern liest nur ueber definierte Read-Only-Tools.
- **Keine Datenlecks (Data Leakage):** ML-Splits muessen strikt chronologisch erfolgen (`train` vor `test`). Lag-Features duerfen nur vergangene Zeitpunkte verwenden.
- **Schema-Sicherheit:** Alle API-Responses und KI-Agenten-Reports muessen gegen strikte Pydantic-v2-Modelle validiert werden.

## Qualitaets-Guardrails (vor jedem Commit)
1. Backend Lint: `ruff check backend`
2. Backend Tests & AI-Evals: `pytest backend/tests -v`
3. Frontend Type-Check & Build: `cd frontend && npx tsc --noEmit && npm run build`
4. Container-Check: `docker compose config`

## Sicherheitsregeln
- Niemals API-Keys oder `.env`-Dateien committen.
- SQL-Queries nur parametrisiert; Agent-Tools arbeiten strikt **read-only**.
- Alle Aktien-Analysen tragen zwingend den Hinweis: *"Keine Anlageberatung — statistische/KI-gestuetzte Auswertung zu Forschungs- und Demonstrationszwecken."*
