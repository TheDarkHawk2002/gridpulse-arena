# ADR-001: PostgreSQL statt CSV-Dateien als Datenspeicher

- **Status:** Akzeptiert
- **Kontext:** Das Projekt verarbeitet stuendliche deutsche Energiedaten (SMARD), taegliche Aktienkurse, ML-Prognosen, Anomalien und KI-Agenten-Traces.
- **Entscheidung:** Einsatz von PostgreSQL 16 (im Docker-Container) mit normalisierten Tabellen, Primaerschluesseln fuer idempotente `UPSERT`-Laeufe und analytischen SQL-Views (`v_daily_energy_summary`, `v_energy_stock_aligned`).
- **Warum:** Verhindert Duplikate bei wiederholtem ETL-Abruf, erlaubt schnelle SQL-Aggregationen (z. B. Join zwischen Energietagen und Handelstagen) und trennt Datenaufnahme sauber von API & Frontend.
- **Konsequenz:** Geringfuegig mehr Setup als lokale CSVs, dafuer produktionsnahe Architektur mit reproduzierbarem Docker-Start.
