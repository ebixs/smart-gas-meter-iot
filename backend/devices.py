"""Per-device credentials.

Each meter gets its own random key, issued once and shown once. The server stores only
SHA-256(key), a short non-secret prefix for support, and timestamps. A device key can
only upload readings for its own ``device_id``; it cannot read anything back. The
operator (admin) token in ``SGM_API_TOKEN`` registers, rotates and revokes devices and
reads data.

Keys look like ``sgmd_<43 url-safe characters>`` (256 bits of randomness), so a plain
SHA-256 is enough: there is nothing to brute-force that a salt would protect.

Bench provisioning without the HTTP API:
    python -m backend.devices create lab-1 --label "bench board #1"
    python -m backend.devices list
    python -m backend.devices rotate lab-1
    python -m backend.devices revoke lab-1
"""
from __future__ import annotations

import argparse
import hashlib
import re
import secrets
import sys
from datetime import datetime, timezone
from typing import Any

from backend.db import Database, IntegrityError, connect

KEY_PREFIX = "sgmd_"
DEVICE_ID_RE = re.compile(r"^[A-Za-z0-9._-]{1,64}$")


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def new_key() -> str:
    return KEY_PREFIX + secrets.token_urlsafe(32)


def key_hash(key: str) -> str:
    return hashlib.sha256(key.encode("utf-8")).hexdigest()


def public(row: Any) -> dict[str, object]:
    return {
        "device_id": row["device_id"], "label": row["label"], "key_prefix": row["key_prefix"],
        "created_at": row["created_at"], "rotated_at": row["rotated_at"],
        "revoked_at": row["revoked_at"], "last_seen_at": row["last_seen_at"],
        "active": row["revoked_at"] is None,
    }


class DeviceError(Exception):
    def __init__(self, status: int, detail: str) -> None:
        super().__init__(detail)
        self.status = status
        self.detail = detail


def create(db: Database, device_id: str, label: str = "") -> tuple[dict[str, object], str]:
    if not DEVICE_ID_RE.match(device_id):
        raise DeviceError(422, "device_id must be 1-64 characters of A-Z a-z 0-9 . _ -")
    key = new_key()
    try:
        with db.transaction(lock_key=f"device:{device_id}"):
            db.run(
                "INSERT INTO devices (device_id, label, key_hash, key_prefix, created_at) VALUES (?, ?, ?, ?, ?)",
                (device_id, label, key_hash(key), key[:12], now()),
            )
    except IntegrityError as exc:
        raise DeviceError(409, "device is already registered; rotate its key instead") from exc
    return public(db.one("SELECT * FROM devices WHERE device_id=?", (device_id,))), key


def rotate(db: Database, device_id: str) -> tuple[dict[str, object], str]:
    key = new_key()
    with db.transaction(lock_key=f"device:{device_id}"):
        changed = db.run(
            "UPDATE devices SET key_hash=?, key_prefix=?, rotated_at=?, revoked_at=NULL WHERE device_id=?",
            (key_hash(key), key[:12], now(), device_id),
        )
    if not changed:
        raise DeviceError(404, "device is not registered")
    return public(db.one("SELECT * FROM devices WHERE device_id=?", (device_id,))), key


def revoke(db: Database, device_id: str) -> dict[str, object]:
    with db.transaction(lock_key=f"device:{device_id}"):
        changed = db.run(
            "UPDATE devices SET revoked_at=? WHERE device_id=? AND revoked_at IS NULL", (now(), device_id)
        )
    row = db.one("SELECT * FROM devices WHERE device_id=?", (device_id,))
    if row is None:
        raise DeviceError(404, "device is not registered")
    if not changed:
        raise DeviceError(409, "device is already revoked")
    return public(row)


def list_devices(db: Database) -> list[dict[str, object]]:
    return [public(r) for r in db.all("SELECT * FROM devices ORDER BY device_id")]


def authenticate(db: Database, key: str) -> str | None:
    """Return the device_id for an active device key, else None."""
    if not key.startswith(KEY_PREFIX):
        return None
    row = db.one("SELECT device_id, key_hash, revoked_at FROM devices WHERE key_hash=?", (key_hash(key),))
    if row is None or row["revoked_at"] is not None:
        return None
    # constant-time confirmation of the indexed match
    if not secrets.compare_digest(row["key_hash"], key_hash(key)):
        return None
    return row["device_id"]


def touch(db: Database, device_id: str) -> None:
    with db.transaction():
        db.run("UPDATE devices SET last_seen_at=? WHERE device_id=?", (now(), device_id))


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Manage per-device API keys (bench provisioning).")
    sub = parser.add_subparsers(dest="command", required=True)
    c = sub.add_parser("create", help="register a device and print its key once")
    c.add_argument("device_id")
    c.add_argument("--label", default="")
    sub.add_parser("list", help="list registered devices (no secrets)")
    r = sub.add_parser("rotate", help="issue a new key; the old one stops working")
    r.add_argument("device_id")
    v = sub.add_parser("revoke", help="disable a device key")
    v.add_argument("device_id")
    args = parser.parse_args(argv)
    try:
        with connect() as db:
            if args.command == "create":
                info, key = create(db, args.device_id, args.label)
                print(f"{info['device_id']}: {key}\nStore it in the device (CONFIG_SGM_API_TOKEN); it is not shown again.")
            elif args.command == "rotate":
                info, key = rotate(db, args.device_id)
                print(f"{info['device_id']}: {key}\nThe previous key no longer works.")
            elif args.command == "revoke":
                print(f"{revoke(db, args.device_id)['device_id']}: revoked")
            else:
                for d in list_devices(db):
                    state = "active" if d["active"] else "revoked"
                    print(f"{d['device_id']:<24} {state:<8} {d['key_prefix']}…  last seen {d['last_seen_at'] or '-'}")
    except DeviceError as exc:
        print(f"error: {exc.detail}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
