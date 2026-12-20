# ADR-006: PyTorch-Benchmark, Prometheus Observability, Kubernetes-Manifeste & Playwright E2E

- **Status:** Akzeptiert
- **Kontext:** Neben klassischem ML (`scikit-learn`) und Docker Compose fordern viele IT-, Data- und QA-Stellen Erfahrung mit Deep Learning (PyTorch), Monitoring (`/metrics`), Kubernetes-Grundlagen und automatisierten UI-End-to-End-Tests.
- **Entscheidung:**
  1. **PyTorch `GridLoadMLP` (`backend/app/ml/pytorch_model.py`):** Schlankes neuronales Netz (CPU-only Wheel fuer kleine Docker-Images), das auf demselben chronologischen Testfenster gegen `HistGradientBoosting`, `Ridge` und die SMARD-Prognose antritt.
  2. **Prometheus `/metrics` (`backend/app/metrics.py`):** Exponiert HTTP-Zaehler, Latenzen, DB-Bestand, bestes ML-MAE und KI-Agenten-Laufzeiten im Standard-Prometheus-Format.
  3. **Kubernetes (`k8s/`):** Deklarative Manifeste (Namespace, StatefulSet + PVC fuer PostgreSQL, Deployments mit Liveness-/Readiness-Probes, Ingress und Scrape-Annotations).
  4. **Playwright E2E (`e2e/`):** Automatisierte Browser-Tests ueber alle 5 UI-Tabs inkl. KI-Agent-Trace und CSV-Demo.
- **Warum:** Zeigt den kompletten Software-Lebenszyklus von Datenaufnahme und ML-Benchmarking ueber Observability und Container-Orchestrierung bis hin zu automatisierter End-to-End-Qualitaetssicherung.
