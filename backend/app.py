"""Telemetry API for synthetic lab data; not yet production-hardened.

Authentication has two roles:

* **device keys** (``sgmd_…``), one per meter, issued by ``POST /api/v1/devices`` or
  ``python -m backend.devices create``: a key may only upload readings for its own
  ``device_id`` and cannot read anything back;
* the **operator token** (``SGM_API_TOKEN``): registers, rotates and revokes devices and
  reads data. It may also upload on the bench; set ``SGM_ADMIN_INGEST=0`` to stop that.

Storage is SQLite by default or PostgreSQL via ``SGM_DATABASE_URL`` (see ``backend/db.py``).
TLS termination, rate limiting and metrology certification are not provided here.
Bind only to a trusted local lab environment until those controls are reviewed.
"""
from __future__ import annotations

import json
import os
import secrets
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Annotated, Any, Literal, Union

from fastapi import Body, Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, StrictInt, TypeAdapter, ValidationError, field_validator, model_validator

DB_PATH = Path(os.environ.get("SGM_DATABASE_PATH", "data/telemetry.sqlite3"))
API_TOKEN = os.environ.get("SGM_API_TOKEN", "")
ADMIN_INGEST = os.environ.get("SGM_ADMIN_INGEST", "1") != "0"
bearer_scheme = HTTPBearer(auto_error=False)
app = FastAPI(title="Smart Gas Meter IoT Lab API", version="0.3.0")
BATCH_MAX = 64


class TelemetryReading(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[1]
    device_id: str = Field(min_length=1, max_length=128)
    sequence: StrictInt = Field(ge=1)
    timestamp: datetime
    uptime_ms: StrictInt = Field(ge=0)
    pulse_count_total: StrictInt = Field(ge=1)
    input_mode: Literal["simulated"]

    @field_validator("device_id")
    @classmethod
    def device_id_not_blank(cls, value: str) -> str:
        if not value.strip():
            raise ValueError("device_id must not be blank")
        return value

    @field_validator("timestamp")
    @classmethod
    def timestamp_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() != timezone.utc.utcoffset(value):
            raise ValueError("timestamp must be UTC")
        return value.astimezone(timezone.utc)


class Period(BaseModel):
    model_config = ConfigDict(extra="forbid")

    calendar: Literal["jalali"]
    start: str = Field(pattern=r"^1[34][0-9]{2}/(0[1-9]|1[0-2])$")
    months: Literal[1, 3]


EventName = Literal[
    "tamper_open", "tamper_closed", "counter_restored", "store_empty", "queue_overflow",
    "implausible_rate", "late_close", "brownout_reset", "watchdog_reset",
]


class TelemetryReadingV2(BaseModel):
    """Bench-firmware contract (schemas/telemetry-v2.schema.json)."""

    model_config = ConfigDict(extra="forbid")

    schema_version: Literal[2]
    device_id: str = Field(pattern=r"^[A-Za-z0-9._-]{1,64}$")
    sequence: StrictInt = Field(ge=1)
    timestamp: datetime
    uptime_ms: StrictInt = Field(ge=0)
    pulse_count_total: StrictInt = Field(ge=0)
    input_mode: Literal["simulated", "bench_pulse"]
    record_type: Literal["interval", "period_close", "event"]
    time_source: Literal["network", "sntp", "backfilled"]
    fw_version: str = Field(min_length=1, max_length=32)
    period: Period | None = None
    events: list[EventName] | None = Field(default=None, min_length=1)
    rssi_dbm: StrictInt | None = Field(default=None, ge=-140, le=0)
    supply_mv: StrictInt | None = Field(default=None, ge=1, le=20000)

    @field_validator("timestamp")
    @classmethod
    def timestamp_must_be_utc(cls, value: datetime) -> datetime:
        if value.tzinfo is None or value.utcoffset() != timezone.utc.utcoffset(value):
            raise ValueError("timestamp must be UTC")
        return value.astimezone(timezone.utc)

    @model_validator(mode="after")
    def period_matches_type(self) -> "TelemetryReadingV2":
        if (self.record_type == "period_close") != (self.period is not None):
            raise ValueError("period is required on period_close records and only allowed there")
        if self.events is not None and len(set(self.events)) != len(self.events):
            raise ValueError("events must be unique")
        return self


AnyReading = Annotated[Union[TelemetryReading, TelemetryReadingV2], Field(discriminator="schema_version")]
READING_ADAPTER: TypeAdapter[Any] = TypeAdapter(AnyReading)


from backend import devices as device_keys  # noqa: E402  (after the models: no import cycle at use)
from backend.db import IntegrityError, connect  # noqa: E402


def row_to_dict(row: Any) -> dict[str, object]:
    return json.loads(row["payload_json"])


@dataclass(frozen=True)
class Principal:
    role: Literal["admin", "device"]
    device_id: str | None = None


def authenticate(credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme)) -> Principal:
    if credentials is None or credentials.scheme.lower() != "bearer":
        raise HTTPException(status_code=401, detail="Bearer token required")
    token = credentials.credentials
    if token.startswith(device_keys.KEY_PREFIX):
        with connect() as db:
            device_id = device_keys.authenticate(db, token)
        if device_id is None:
            raise HTTPException(status_code=401, detail="Unknown or revoked device key")
        return Principal("device", device_id)
    if not API_TOKEN:
        raise HTTPException(status_code=503, detail="API token is not configured")
    if not secrets.compare_digest(token, API_TOKEN):
        raise HTTPException(status_code=401, detail="Invalid bearer token")
    return Principal("admin")


def require_admin(principal: Principal = Depends(authenticate)) -> Principal:
    if principal.role != "admin":
        raise HTTPException(status_code=403, detail="Device keys can only upload readings")
    return principal


def require_ingest(principal: Principal = Depends(authenticate)) -> Principal:
    if principal.role == "admin" and not ADMIN_INGEST:
        raise HTTPException(status_code=403, detail="Uploads need a device key (SGM_ADMIN_INGEST=0)")
    return principal


# kept for existing imports: read endpoints use the operator token
require_api_token = require_admin


@app.get("/dashboard", include_in_schema=False)
def dashboard() -> FileResponse:
    return FileResponse(Path(__file__).parent / "static" / "index.html")


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok", "mode": "synthetic-lab-only"}


def store_reading(reading: TelemetryReading | TelemetryReadingV2, principal: Principal | None = None) -> dict[str, object]:
    """Idempotent insert with ordering checks. Raises HTTPException(403/409) on refusal."""
    if principal is not None and principal.role == "device" and principal.device_id != reading.device_id:
        raise HTTPException(status_code=403, detail="device key does not match the record's device_id")
    payload = reading.model_dump(mode="json", exclude_none=True)
    payload["timestamp"] = reading.timestamp.astimezone(timezone.utc).isoformat(timespec="microseconds").replace("+00:00", "Z")
    payload_json = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    # uptime_ms restarts at every reboot of a v2 device, so it only orders v1 simulator streams.
    check_uptime = reading.schema_version == 1
    for attempt in range(2):
        try:
            with connect() as db, db.transaction(lock_key=f"readings:{reading.device_id}"):
                existing = db.one(
                    "SELECT payload_json FROM readings WHERE device_id=? AND sequence=?",
                    (reading.device_id, reading.sequence),
                )
                if existing:
                    if existing["payload_json"] != payload_json:
                        raise HTTPException(status_code=409, detail="sequence already exists with a different payload")
                    return {"accepted": True, "duplicate": True, "device_id": reading.device_id, "sequence": reading.sequence}
                previous = db.one(
                    """SELECT sequence, timestamp, uptime_ms, pulse_count_total FROM readings
                       WHERE device_id=? AND sequence < ? ORDER BY sequence DESC LIMIT 1""",
                    (reading.device_id, reading.sequence),
                )
                following = db.one(
                    """SELECT sequence, timestamp, uptime_ms, pulse_count_total FROM readings
                       WHERE device_id=? AND sequence > ? ORDER BY sequence ASC LIMIT 1""",
                    (reading.device_id, reading.sequence),
                )
                if previous and (
                    payload["timestamp"] < previous["timestamp"]
                    or (check_uptime and reading.uptime_ms < previous["uptime_ms"])
                    or reading.pulse_count_total < previous["pulse_count_total"]
                ):
                    raise HTTPException(
                        status_code=409,
                        detail="timestamp, uptime and cumulative pulse count must not decrease by sequence",
                    )
                if following and (
                    payload["timestamp"] > following["timestamp"]
                    or (check_uptime and reading.uptime_ms > following["uptime_ms"])
                    or reading.pulse_count_total > following["pulse_count_total"]
                ):
                    raise HTTPException(
                        status_code=409,
                        detail="record conflicts with a later sequence's timestamp, uptime or pulse count",
                    )
                db.run(
                    """INSERT INTO readings
                    (device_id, sequence, timestamp, uptime_ms, pulse_count_total, input_mode, payload_json)
                    VALUES (?, ?, ?, ?, ?, ?, ?)""",
                    (
                        reading.device_id, reading.sequence, payload["timestamp"],
                        reading.uptime_ms, reading.pulse_count_total, reading.input_mode, payload_json,
                    ),
                )
            break
        except IntegrityError:
            # another upload of the same (device, sequence) won the race: re-check as a duplicate
            if attempt:
                raise HTTPException(status_code=409, detail="concurrent conflicting upload") from None
    if principal is not None and principal.role == "device":
        with connect() as db:
            device_keys.touch(db, reading.device_id)
    return {"accepted": True, "duplicate": False, "device_id": reading.device_id, "sequence": reading.sequence}


@app.post("/api/v1/readings", status_code=201)
def ingest_reading(
    reading: AnyReading, principal: Principal = Depends(require_ingest)
) -> dict[str, object]:
    return store_reading(reading, principal)


@app.post("/api/v1/readings/batch")
def ingest_batch(
    records: list[dict[str, Any]] = Body(..., min_length=1, max_length=BATCH_MAX),
    principal: Principal = Depends(require_ingest),
) -> dict[str, object]:
    """Store-and-forward upload from the firmware: each record is validated and stored
    on its own, so one bad record is reported instead of blocking the device queue."""
    results: list[dict[str, object]] = []
    for index, raw in enumerate(records):
        try:
            reading = READING_ADAPTER.validate_python(raw)
        except ValidationError as exc:
            results.append({"index": index, "status": "invalid",
                            "detail": [e["msg"] for e in exc.errors()][:3]})
            continue
        try:
            outcome = store_reading(reading, principal)
            results.append({"index": index, "sequence": reading.sequence,
                            "status": "duplicate" if outcome["duplicate"] else "stored"})
        except HTTPException as exc:
            results.append({"index": index, "sequence": reading.sequence,
                            "status": "forbidden" if exc.status_code == 403 else "conflict",
                            "detail": exc.detail})
    stored = sum(r["status"] in ("stored", "duplicate") for r in results)
    return {"received": len(records), "stored": stored, "results": results}


@app.get("/api/v1/devices/{device_id}/latest")
def latest_reading(device_id: str, _: Principal = Depends(require_admin)) -> dict[str, object]:
    with connect() as db:
        row = db.one(
            "SELECT payload_json FROM readings WHERE device_id=? ORDER BY sequence DESC LIMIT 1",
            (device_id,),
        )
    if row is None:
        raise HTTPException(status_code=404, detail="device has no readings")
    return row_to_dict(row)


@app.get("/api/v1/reports/consumption")
def consumption_report(
    device_id: str = Query(min_length=1, max_length=128),
    start: datetime = Query(),
    end: datetime = Query(),
    _: Principal = Depends(require_admin),
) -> dict[str, object]:
    if start.tzinfo is None or end.tzinfo is None:
        raise HTTPException(status_code=422, detail="start and end must include a timezone")
    start_utc = start.astimezone(timezone.utc)
    end_utc = end.astimezone(timezone.utc)
    if end_utc <= start_utc:
        raise HTTPException(status_code=422, detail="end must be after start")
    start_text = start_utc.isoformat(timespec="microseconds").replace("+00:00", "Z")
    end_text = end_utc.isoformat(timespec="microseconds").replace("+00:00", "Z")
    with connect() as db:
        baseline = db.one(
            """SELECT pulse_count_total FROM readings
               WHERE device_id=? AND timestamp < ?
               ORDER BY timestamp DESC, sequence DESC LIMIT 1""",
            (device_id, start_text),
        )
        rows = db.all(
            """SELECT payload_json FROM readings
               WHERE device_id=? AND timestamp >= ? AND timestamp <= ?
               ORDER BY timestamp, sequence""",
            (device_id, start_text, end_text),
        )
    if not rows:
        raise HTTPException(status_code=404, detail="no readings in requested time range")
    records = [row_to_dict(row) for row in rows]
    initial = baseline["pulse_count_total"] if baseline else records[0]["pulse_count_total"]
    final = records[-1]["pulse_count_total"]
    delta = max(0, int(final) - int(initial))
    return {
        "device_id": device_id,
        "start": start_text,
        "end": end_text,
        "reading_count": len(records),
        "initial_pulse_count": initial,
        "baseline_source": "last_reading_before_start" if baseline else "first_reading_in_range",
        "final_pulse_count": final,
        "pulse_delta": delta,
        "consumption_volume": None,
        "note": "Pulse delta only. If baseline_source is first_reading_in_range, pulses before the first in-range reading are not counted. Volume requires a verified meter-specific pulse constant; this report is not a bill.",
    }


# ---------------------------------------------------------------------------- device registry
class DeviceCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    device_id: str = Field(pattern=r"^[A-Za-z0-9._-]{1,64}$")
    label: str = Field(default="", max_length=120)


def _device_call(fn, *args):  # type: ignore[no-untyped-def]
    try:
        with connect() as db:
            return fn(db, *args)
    except device_keys.DeviceError as exc:
        raise HTTPException(status_code=exc.status, detail=exc.detail) from None


@app.post("/api/v1/devices", status_code=201)
def register_device(body: DeviceCreate, _: Principal = Depends(require_admin)) -> dict[str, object]:
    """Register a meter and return its key. The key is shown only in this response."""
    info, key = _device_call(device_keys.create, body.device_id, body.label)
    return {**info, "device_key": key, "note": "Store this key in the device now; it is not shown again."}


@app.get("/api/v1/devices")
def list_registered_devices(_: Principal = Depends(require_admin)) -> dict[str, object]:
    return {"devices": _device_call(device_keys.list_devices)}


@app.post("/api/v1/devices/{device_id}/rotate")
def rotate_device_key(device_id: str, _: Principal = Depends(require_admin)) -> dict[str, object]:
    info, key = _device_call(device_keys.rotate, device_id)
    return {**info, "device_key": key, "note": "The previous key no longer works."}


@app.post("/api/v1/devices/{device_id}/revoke")
def revoke_device_key(device_id: str, _: Principal = Depends(require_admin)) -> dict[str, object]:
    return _device_call(device_keys.revoke, device_id)
