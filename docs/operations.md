# Operations

## Local
Copy `.env.example` to `.env` and generate unique values for `POSTGRES_PASSWORD` and `SECRET_KEY`. Run `docker compose up --build`.

Image OCR requires the Tesseract binary and Portuguese language pack in the worker container. PDF text extraction is supported; scanned PDFs currently need another OCR adapter.

## CI
No repository secrets are needed: `.github/workflows/ci.yml` generates a masked, single-use PostgreSQL password and Django `SECRET_KEY` for each run. The backend job runs `ruff check` (rules pinned in `backend/ruff.toml`), `makemigrations --check`, migrations against PostgreSQL 16, and the full test suite (`manage.py test apps config`). The frontend job builds the app.

Locally, run the backend tests without PostgreSQL: `python manage.py test apps config --settings=config.settings_test`.

## Production
Use TLS, a proper WSGI/ASGI server, private receipt storage, secrets management, database backups, Redis monitoring, error reporting, and queue-depth alerts. Do not deploy the development Docker Compose unchanged.

## OCR
Extraction is heuristic, not LLM-backed. Users must explicitly confirm extracted values before they become expenses. No AI model classification or scanned-PDF OCR is implemented.
