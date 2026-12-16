# Operations

## Local
Copy `.env.example` to `.env` and generate unique values for `POSTGRES_PASSWORD` and `SECRET_KEY`. Run `docker compose up --build`.

The Compose stack runs the API, a Celery worker, and Celery beat. Beat schedules a receipt recovery sweep every minute. It re-enqueues pending receipts whose last dispatch is older than five minutes and recovers processing receipts whose worker lease is older than twenty minutes. OCR tasks have a 14-minute soft and 15-minute hard time limit; late acknowledgements and worker-loss rejection allow broker redelivery. Keep exactly one beat scheduler active for this project.

PostgreSQL connection and statement timeouts default to five seconds and ten seconds. Override them with `POSTGRES_CONNECT_TIMEOUT` and `POSTGRES_STATEMENT_TIMEOUT_MS` if the deployment has different latency requirements.

Image OCR requires the Tesseract binary and Portuguese language pack in the worker container. PDF text extraction is supported; scanned PDFs currently need another OCR adapter.

## CI
No repository secrets are needed: `.github/workflows/ci.yml` generates a masked, single-use PostgreSQL password and Django `SECRET_KEY` for each run. The backend job runs `ruff check` (rules pinned in `backend/ruff.toml`), `makemigrations --check`, migrations against PostgreSQL 16, and the full test suite (`manage.py test apps config`). The frontend job builds the app.

Locally, run the backend tests without PostgreSQL: `python manage.py test apps config --settings=config.settings_test`.

## Production
Use TLS, a proper WSGI/ASGI server, private receipt storage, secrets management, database backups, Redis monitoring, error reporting, and queue-depth alerts. Deploy one Celery beat instance alongside the API and workers, and configure the same database timeout environment variables. Do not deploy the development Docker Compose unchanged.

## OCR
Extraction is heuristic, not LLM-backed. Users must explicitly confirm extracted values before they become expenses. No AI model classification or scanned-PDF OCR is implemented.
