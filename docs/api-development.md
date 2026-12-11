# Development API — synthetic telemetry only

The API uses FastAPI with SQLite by default (or PostgreSQL, see below) to exercise the telemetry contract without hardware.

## Run locally

Use Python 3.12 or newer in a virtual environment:

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt "httpx>=0.27,<1"
export SGM_API_TOKEN="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
uvicorn backend.app:app --reload
```

Open `http://127.0.0.1:8000/dashboard` for the lab dashboard or `http://127.0.0.1:8000/docs` for the interactive API documentation. In a second terminal, send a short synthetic test batch with `python simulator/push_to_api.py --device-id lab-run-001 --pulses 5`; it reads a device key from `SGM_DEVICE_KEY`, or falls back to the operator token in `SGM_API_TOKEN`. Use a new device ID for a fresh sequence-1 test run. The default database is `data/telemetry.sqlite3`; set `SGM_DATABASE_PATH` to change it.

## Two kinds of credentials

| Credential | Who holds it | What it may do |
|---|---|---|
| Operator token `SGM_API_TOKEN` | the person running the service | register, rotate and revoke devices; read readings and reports; upload on the bench unless `SGM_ADMIN_INGEST=0` |
| Device key `sgmd_…` | one meter | upload readings **for its own `device_id` only**; it cannot read anything |

Register a meter and get its key (shown once — only its SHA-256 hash is stored):

```bash
python -m backend.devices create lab-run-001 --label "bench board A"   # or POST /api/v1/devices
export SGM_DEVICE_KEY="sgmd_…"                                        # put the same value in the firmware's CONFIG_SGM_API_TOKEN
python simulator/push_to_api.py --device-id lab-run-001 --pulses 5
python -m backend.devices rotate lab-run-001    # new key, the old one stops working
python -m backend.devices revoke lab-run-001    # key rejected from now on
```

A device key used for another `device_id` gets HTTP 403 (in a batch, that record's status is `forbidden`); an unknown, rotated-out or revoked key gets 401.

## Database

`SGM_DATABASE_URL` selects the store: `sqlite:///path/to/file.sqlite3` (default `data/telemetry.sqlite3`) or `postgresql://user:password@host:5432/dbname` (install `requirements-postgres.txt`). Schema changes are versioned migrations recorded in `schema_migrations` and applied on first connect. Writes for one device are serialised (`BEGIN IMMEDIATE` on SQLite, a transaction-scoped advisory lock on PostgreSQL), so concurrent retries of the same record store one row. CI runs the device-key tests against a PostgreSQL 16 service.

Suggested production settings: PostgreSQL, `SGM_ADMIN_INGEST=0`, a long random `SGM_API_TOKEN` kept in a secret store, TLS terminated by a reverse proxy in front of uvicorn, and regular database backups with a tested restore.

## Endpoints

- `GET /health` — reports that this is a synthetic lab API.
- `POST /api/v1/readings` — validates and stores a synthetic telemetry record (device key for that `device_id`, or the operator token on the bench). `POST /api/v1/readings/batch` does the same for up to a batch of records and reports a status per record.
- `GET /api/v1/devices/{device_id}/latest` — returns the highest-sequence record for a device (operator token).
- `GET /api/v1/reports/consumption?device_id=lab-1&start=2026-01-01T00:00:00Z&end=2026-01-02T00:00:00Z` — returns pulse delta, not gas volume (operator token).
- `POST /api/v1/devices`, `GET /api/v1/devices`, `POST /api/v1/devices/{id}/rotate`, `POST /api/v1/devices/{id}/revoke` — device registry (operator token).

## Data integrity behavior

The unique key is `(device_id, sequence)`. Re-sending the same payload is idempotent; sending a different payload for an already-used sequence returns HTTP 409. This supports retry-safe delivery from an offline queue while preserving duplicate conflict detection. Delayed records may arrive out of order, but the API checks neighboring sequence numbers so timestamps, cumulative pulse count and uptime remain monotonic as sequence increases.

The report only calculates a pulse-counter delta. It returns `baseline_source` so consumers can tell whether the baseline came from the last reading before the range or the first reading inside it. When there is no pre-range reading, pulses before the first in-range sample cannot be counted. It deliberately returns `consumption_volume: null` because a verified meter-specific pulse constant has not been provided. Do not use the result as an invoice or as evidence of actual gas volume.

## Important security limitation

**Not production-ready yet.** Each meter now has its own revocable key and PostgreSQL is supported, but keys are bearer secrets sent over whatever transport you give them, the firmware stores its key in plain configuration (no secure element or flash encryption is set up), and the service has no TLS configuration, rate limiting, retention controls or audited backup setup of its own. Do not expose it to the public internet or connect it to an operational meter. Before deployment, review key provisioning at manufacture, protected key storage on the device, authenticated transport (TLS / mutual TLS), authorization, input/rate limits, key rotation, database migrations/backups, observability, and threat modeling.

All records are restricted to `input_mode: simulated`. This API does not validate physical electronics, certify metrology, detect leaks, or establish regulatory compliance.
