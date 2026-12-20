# ADR-002: Deterministisches ML fuer Zahlen, KI-Agent nur mit Read-Only-Tools fuer Erklaerungen

- **Status:** Akzeptiert
- **Kontext:** LLMs neigen bei Zeitreihen-Mathematik zu Halluzinationen, sind aber stark im Strukturieren, Einordnen und Erklaeren komplexer Zusammenhaenge.
- **Entscheidung:**
  1. Prognosen (Offizielle SMARD-Prognose vs. eigenes `HistGradientBoosting`- & `Ridge`-Modell) sowie Aktien-Event-Studies laufen rein deterministisch in Python/SQL.
  2. Der KI-Analyse-Agent ruft explizite **Read-Only-Tools** auf (`query_energy_summary`, `get_anomalies`, `compare_models`, `get_stock_event_impact`), protokolliert jeden Schritt im `tool_trace` und liefert ein Pydantic-validiertes JSON (`AgentReport`).
- **Warum:** Hohe Nachvollziehbarkeit, messbare Genauigkeit (MAE/RMSE) und keine erfundenen Zahlen. Zudem existiert ein kostenloser Local-Tool-Modus, damit die App auch ohne bezahlten API-Key 100 % reproduzierbar laeuft.
