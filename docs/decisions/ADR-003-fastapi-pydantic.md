# ADR-003: FastAPI + Pydantic v2 als Backend-Schnittstelle

- **Status:** Akzeptiert
- **Kontext:** Frontend, CSV-Upload, ETL-Trigger und KI-Agent benoetigen eine typsichere, dokumentierte REST-API.
- **Entscheidung:** Python FastAPI mit Pydantic v2 fuer Request-/Response-Validierung und automatisch generierter OpenAPI/Swagger-Dokumentation unter `/docs`.
- **Warum:** Direkte Integration mit dem Python-ML-Stack (`pandas`, `scikit-learn`), extrem geringe Latenz und sofortige Vertragssicherheit zwischen Backend und TypeScript-Frontend.
