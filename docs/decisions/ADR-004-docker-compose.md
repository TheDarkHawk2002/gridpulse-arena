# ADR-004: Docker Compose fuer reproduzierbare Multi-Service-Umgebung

- **Status:** Akzeptiert
- **Kontext:** Die Anwendung besteht aus drei Diensten: PostgreSQL-Datenbank, Python-API/ML-Backend und React-Frontend.
- **Entscheidung:** Vollstaendige Containerisierung via Multi-Stage-`Dockerfile`s und `docker-compose.yml` mit Healthchecks (`depends_on: condition: service_healthy`).
- **Warum:** Jeder Entwickler oder Recruiter kann den gesamten Stack mit einem einzigen Befehl (`docker compose up --build`) ohne manuelle Datenbank- oder Node-Installation lokal starten.
