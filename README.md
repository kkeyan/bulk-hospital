# Hospital Bulk Processing API

A Flask-based bulk processing service that integrates with the Hospital Directory API to handle CSV uploads and batch-create hospital records.

## Overview

This service accepts a CSV file of hospital records, validates it, concurrently creates each hospital in the external Hospital Directory API under a shared batch ID, and activates the entire batch once all records are successfully created. Results are persisted to MySQL and can be retrieved at any time via a dedicated endpoint.

## Project Structure

```
app/
  __init__.py             Application factory
  config.py               Environment-based configuration
  extensions.py           SQLAlchemy instance
  responses.py            Response helper functions
  routes.py               Blueprint route handlers
  services/
    bulk_service.py       Bulk upload orchestration with concurrent processing
    hospital_client.py    External API client with retry logic
    csv_validator.py      CSV parsing and validation
  models/
    batch.py              Batch and HospitalResult ORM models
tests/
  conftest.py             Shared fixtures
  test_bulk_upload.py     Bulk upload endpoint tests
  test_csv_validation.py  CSV validation endpoint tests
  test_health.py          Health endpoint tests
  test_hospital_client.py Client unit tests
  test_models.py          Model serialisation tests
run.py                    Application entry point
requirements.txt          Python dependencies
Dockerfile                Container build
docker-compose.yml        Local development stack
render.yaml               Render deployment configuration
.env.example              Environment variable template
```

## Environment Variables

Copy `.env.example` to `.env` and fill in your values before running locally.

| Variable | Default | Description |
|---|---|---|
| `FLASK_ENV` | `development` | Runtime environment: `development`, `production`, or `testing` |
| `SECRET_KEY` | none | Flask secret key. Required in production. |
| `DATABASE_URL` | `sqlite:///paribus.db` | SQLAlchemy connection URI. MySQL format: `mysql+pymysql://user:pass@host:3306/db` |
| `HOSPITAL_API_BASE_URL` | `https://hospital-directory.onrender.com` | Base URL of the external Hospital Directory API |
| `CORS_ORIGINS` | `*` | Comma-separated list of allowed origins, or `*` to allow all |
| `PORT` | `5000` | Port the development server listens on |
| `REQUEST_TIMEOUT` | `30` | Timeout in seconds for each external API call |
| `MAX_RETRY_ATTEMPTS` | `3` | Number of retry attempts on transient network failures |

## Running Locally

### Prerequisites

- Python 3.8+
- MySQL running locally, or leave `DATABASE_URL` unset to use SQLite

### Setup

```bash
python -m venv venv

# macOS / Linux
source venv/bin/activate

# Windows
venv\Scripts\activate

pip install -r requirements.txt
cp .env.example .env
```

Edit `.env` with your database credentials and other values, then:

```bash
python run.py
```

The API will be available at `http://localhost:5000`.

### Quick start with SQLite

Skip MySQL entirely by leaving `DATABASE_URL` unset or setting it to `sqlite:///paribus.db`. The file is created automatically on first run.

## Running with Docker

Docker Compose starts the Flask app and a MySQL instance together. Credentials in `docker-compose.yml` are for local development only.

```bash
docker compose up --build
```

Services started:
- `app` on `http://localhost:5000`
- `mysql` on port `3306`

The app waits for MySQL to pass its healthcheck before starting.

```bash
docker compose down -v
```

## Deploying to Render

This project includes a `render.yaml` for one-click deployment. Render does not provide managed MySQL, so you need an external MySQL instance (Railway, Aiven, or Clever Cloud all have free tiers).

1. Push the repository to GitHub.
2. Create a new Web Service on Render and connect the repository. Render detects `render.yaml` automatically.
3. In the Render dashboard, set the `DATABASE_URL` environment variable to your external MySQL connection string:
   ```
   mysql+pymysql://<user>:<password>@<host>:3306/<database>
   ```
4. Deploy. `SECRET_KEY` is generated automatically by Render.

## Running Tests

```bash
pytest tests/ -v
```

Tests use an in-memory SQLite database and mock all external API calls. No network access or running database is required.

## API Endpoints

### POST /hospitals/bulk

Accepts a CSV file via multipart form upload. Validates the file, concurrently creates each hospital in the external API, and activates the batch if all rows succeed.

**Request:** `multipart/form-data` with field `file` containing a `.csv` file.

**CSV format:**

```
name,address,phone
General Hospital,123 Main St,555-1234
City Clinic,456 Oak Ave,
```

Rules:
- `name` and `address` are required per row.
- `phone` is optional. The column may be omitted entirely or left blank per row.
- Maximum 20 rows.

**Response (200):**

```json
{
  "batch_id": "550e8400-e29b-41d4-a716-446655440000",
  "total_hospitals": 2,
  "processed_hospitals": 2,
  "failed_hospitals": 0,
  "processing_time_seconds": 0.843,
  "batch_activated": true,
  "hospitals": [
    {
      "row": 1,
      "hospital_id": 101,
      "name": "General Hospital",
      "status": "created_and_activated"
    },
    {
      "row": 2,
      "hospital_id": 102,
      "name": "City Clinic",
      "status": "created_and_activated"
    }
  ]
}
```

**Status codes:**

| Code | Reason |
|---|---|
| `200` | Full or partial processing result |
| `400` | Invalid CSV (missing file, wrong extension, missing headers, empty required fields) |
| `413` | CSV contains more than 20 rows |
| `502` | All hospitals failed due to the external API being unavailable |
| `500` | Unexpected server error |

**Hospital result statuses:**

| Status | Meaning |
|---|---|
| `created_and_activated` | Created and batch successfully activated |
| `created` | Created but batch not activated |
| `failed` | Creation failed |
| `activation_failed` | Created but batch activation call failed |

### GET /hospitals/bulk/`<batch_id>`

Returns the stored processing result for a previously submitted batch.

**Response (200):**

```json
{
  "batch_id": "550e8400-e29b-41d4-a716-446655440000",
  "total_hospitals": 2,
  "processed_hospitals": 2,
  "failed_hospitals": 0,
  "processing_time_seconds": 0.843,
  "batch_activated": true,
  "status": "completed",
  "created_at": "2025-01-01T00:00:00+00:00",
  "hospitals": [...]
}
```

Returns `404` if the batch ID does not exist.

### POST /hospitals/validate-csv

Validates a CSV file without calling the external API. Use this to pre-check a file before uploading.

**Response (200 - valid):**

```json
{
  "valid": true,
  "total_rows": 2,
  "hospitals": [
    { "name": "General Hospital", "address": "123 Main St", "phone": "555-1234" }
  ]
}
```

**Response (400 - invalid):**

```json
{
  "valid": false,
  "error": "Row 1: name is required; Row 3: address is required"
}
```

### GET /health

Returns service and database health.

**Response (200):**

```json
{
  "status": "healthy",
  "service": "hospital-bulk-processing-api",
  "database": "healthy"
}
```

Returns `503` with `"status": "degraded"` if the database connection fails.

## Sample curl Commands

**Upload a CSV file:**

```bash
curl -X POST http://localhost:5000/hospitals/bulk \
  -F "file=@hospitals.csv"
```

**Retrieve a batch result:**

```bash
curl http://localhost:5000/hospitals/bulk/550e8400-e29b-41d4-a716-446655440000
```

**Validate a CSV without processing:**

```bash
curl -X POST http://localhost:5000/hospitals/validate-csv \
  -F "file=@hospitals.csv"
```

**Health check:**

```bash
curl http://localhost:5000/health
```

## Sample CSV

```csv
name,address,phone
General Hospital,123 Main St,555-1234
City Clinic,456 Oak Ave,
Riverside Medical Center,789 River Rd,555-9999
```

## Design Decisions

**Concurrent hospital creation:** All hospital records in a batch are created via the external API in parallel using `ThreadPoolExecutor`. Workers are capped at 5 to avoid overwhelming the external service. Results are stored by row index so the response always preserves CSV row order regardless of which requests complete first.

**Atomic activation:** The batch is activated only if every hospital row is created successfully. A single failure skips activation and leaves all created hospitals in inactive state in the external API. This is intentional: a partially active batch would be inconsistent from the consumer's perspective.

**Retry on transient failures only:** The external API client retries on `ConnectionError` and `Timeout` only, not on HTTP error responses. Retrying a `POST` on 5xx risks creating duplicate records if the server processed the request before failing to respond.

**Response helpers:** All routes use `success()` and `error()` helpers from `app/responses.py` instead of calling `jsonify` directly. This centralises serialisation and enforces a consistent response shape across every endpoint.

**MySQL for persistence:** Batch results are stored in MySQL so they survive server restarts and can be retrieved long after the upload request completes. SQLite is used automatically when `DATABASE_URL` is not set, which covers local development and the test suite.

**Application factory pattern:** `create_app(config_name)` initialises the app, extensions, CORS, and blueprints. Passing `"testing"` returns an app wired to an in-memory SQLite database, making tests fast and infrastructure-free.

**CORS:** `Flask-Cors` handles preflight and response headers globally. Individual routes also handle `OPTIONS` manually as a secondary fallback.

## Known Limitations

- No rollback on partial failure. Hospitals created before a failing row remain in the external API as inactive records.
- The external Hospital Directory API is hosted on Render's free tier and may have cold start latency on the first request after a period of inactivity.
- For batch sizes significantly larger than 20, a task queue (Celery, RQ) would be needed to avoid blocking the HTTP worker for the duration of processing.
- `processing_time_seconds` is wall-clock time including all network calls and is not a CPU-time measure.
