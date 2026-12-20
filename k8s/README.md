# Kubernetes Deployment (GridPulse Arena)

Enthält alle produktionsnahen Manifeste im Namespace `gridpulse`:
- `namespace.yaml` — Namespace `gridpulse`
- `postgres.yaml` — PostgreSQL 16 `StatefulSet` + `PersistentVolumeClaim` (2 GiB) + `Service`
- `backend.yaml` — FastAPI + ML + Prometheus `/metrics` (`Deployment`, 2 Replikate, Readiness-/Liveness-Probes)
- `frontend.yaml` — React/Nginx (`Deployment`, 2 Replikate)
- `ingress.yaml` — Routing für `/`, `/api`, `/metrics` und `/docs`
- `daily-eval-cronjob.yaml` — Kubernetes **`CronJob` (`batch/v1`)** + kleines `100Mi`-PVC: startet 1× täglich um 07:00 UTC, vergleicht Prognose vs. SMARD-Realität, speichert 1 kompakte Zeile in `/data/daily_eval_log.csv` + `daily_history.sqlite` und beendet den Pod sofort wieder (`ttlSecondsAfterFinished: 300`).

## Lokal mit Docker Desktop Kubernetes testen

1. In **Docker Desktop** -> *Settings -> Kubernetes -> Enable Kubernetes* aktivieren.
2. Images lokal bauen (`docker compose build`).
3. Manifeste anwenden:
   ```powershell
   kubectl apply -f k8s/
   kubectl get all,cronjob -n gridpulse
   ```
4. Tages-Job testweise sofort einmal manuell auslösen:
   ```powershell
   kubectl create job --from=cronjob/gridpulse-daily-eval manual-test -n gridpulse
   kubectl logs -n gridpulse job/manual-test
   ```
5. Alles wieder komplett stoppen / aufräumen (0 % Last):
   ```powershell
   kubectl delete namespace gridpulse
   ```
