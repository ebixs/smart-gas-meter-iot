"""Per-device keys, operator-only reads, and the storage layer (SQLite always, PostgreSQL if given)."""

import os
import tempfile
import threading
import unittest
from pathlib import Path

from fastapi.testclient import TestClient

os.environ.setdefault("SGM_API_TOKEN", "test-only-token")

from backend import app as backend_app  # noqa: E402
from backend import db as backend_db  # noqa: E402
from backend import devices  # noqa: E402

ADMIN = {"Authorization": "Bearer test-only-token"}


def reading(device_id="lab-1", sequence=1, pulses=None):
    return {
        "schema_version": 1,
        "device_id": device_id,
        "sequence": sequence,
        "timestamp": f"2026-01-01T00:00:{sequence:02d}Z",
        "uptime_ms": sequence * 1000,
        "pulse_count_total": sequence if pulses is None else pulses,
        "input_mode": "simulated",
    }


class DeviceKeyTests(unittest.TestCase):
    def setUp(self):
        self.tempdir = tempfile.TemporaryDirectory()
        backend_app.DB_PATH = Path(self.tempdir.name) / "keys.sqlite3"
        backend_app.ADMIN_INGEST = True
        self.client = TestClient(backend_app.app)

    def tearDown(self):
        backend_app.ADMIN_INGEST = True
        self.client.close()
        self.tempdir.cleanup()

    def register(self, device_id="lab-1"):
        response = self.client.post("/api/v1/devices", json={"device_id": device_id, "label": "bench"}, headers=ADMIN)
        self.assertEqual(response.status_code, 201, response.text)
        body = response.json()
        self.assertTrue(body["device_key"].startswith("sgmd_"))
        return {"Authorization": f"Bearer {body['device_key']}"}

    def test_key_is_shown_once_and_only_its_hash_is_stored(self):
        key = self.register()["Authorization"].split()[1]
        listing = self.client.get("/api/v1/devices", headers=ADMIN).json()["devices"]
        self.assertEqual([d["device_id"] for d in listing], ["lab-1"])
        self.assertNotIn(key, str(listing))
        with backend_db.connect() as db:
            row = db.one("SELECT key_hash FROM devices WHERE device_id=?", ("lab-1",))
        self.assertEqual(row["key_hash"], devices.key_hash(key))

    def test_duplicate_registration_is_rejected(self):
        self.register()
        again = self.client.post("/api/v1/devices", json={"device_id": "lab-1"}, headers=ADMIN)
        self.assertEqual(again.status_code, 409)

    def test_device_key_uploads_its_own_readings(self):
        key = self.register()
        response = self.client.post("/api/v1/readings", json=reading(), headers=key)
        self.assertEqual(response.status_code, 201, response.text)
        seen = self.client.get("/api/v1/devices", headers=ADMIN).json()["devices"][0]["last_seen_at"]
        self.assertIsNotNone(seen)

    def test_device_key_cannot_upload_for_another_device(self):
        key = self.register("lab-1")
        response = self.client.post("/api/v1/readings", json=reading(device_id="lab-2"), headers=key)
        self.assertEqual(response.status_code, 403)

    def test_batch_marks_foreign_records_forbidden(self):
        key = self.register("lab-1")
        response = self.client.post(
            "/api/v1/readings/batch",
            json=[reading("lab-1", 1), reading("lab-2", 1)],
            headers=key,
        )
        self.assertEqual(response.status_code, 200, response.text)
        statuses = [r["status"] for r in response.json()["results"]]
        self.assertEqual(statuses, ["stored", "forbidden"])

    def test_device_key_cannot_read_or_manage(self):
        key = self.register()
        self.assertEqual(self.client.get("/api/v1/devices/lab-1/latest", headers=key).status_code, 403)
        self.assertEqual(self.client.get("/api/v1/devices", headers=key).status_code, 403)
        self.assertEqual(
            self.client.post("/api/v1/devices", json={"device_id": "lab-9"}, headers=key).status_code, 403
        )

    def test_rotation_replaces_the_key(self):
        old = self.register()
        rotated = self.client.post("/api/v1/devices/lab-1/rotate", headers=ADMIN)
        self.assertEqual(rotated.status_code, 200)
        new = {"Authorization": f"Bearer {rotated.json()['device_key']}"}
        self.assertEqual(self.client.post("/api/v1/readings", json=reading(), headers=old).status_code, 401)
        self.assertEqual(self.client.post("/api/v1/readings", json=reading(), headers=new).status_code, 201)

    def test_revoked_key_is_rejected(self):
        key = self.register()
        self.assertEqual(self.client.post("/api/v1/devices/lab-1/revoke", headers=ADMIN).status_code, 200)
        self.assertEqual(self.client.post("/api/v1/readings", json=reading(), headers=key).status_code, 401)
        self.assertEqual(self.client.post("/api/v1/devices/lab-1/revoke", headers=ADMIN).status_code, 409)

    def test_unknown_device_key_is_rejected(self):
        bogus = {"Authorization": "Bearer sgmd_not-a-real-key"}
        self.assertEqual(self.client.post("/api/v1/readings", json=reading(), headers=bogus).status_code, 401)

    def test_admin_ingest_can_be_switched_off(self):
        backend_app.ADMIN_INGEST = False
        self.assertEqual(self.client.post("/api/v1/readings", json=reading(), headers=ADMIN).status_code, 403)
        key = self.register()
        self.assertEqual(self.client.post("/api/v1/readings", json=reading(), headers=key).status_code, 201)

    def test_concurrent_identical_uploads_store_one_row(self):
        key = self.register()
        results = []

        def send():
            results.append(self.client.post("/api/v1/readings", json=reading(), headers=key).status_code)

        threads = [threading.Thread(target=send) for _ in range(8)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()
        self.assertEqual(results, [201] * 8)
        with backend_db.connect() as db:
            self.assertEqual(db.one("SELECT COUNT(*) AS n FROM readings")["n"], 1)


class MigrationTests(unittest.TestCase):
    def test_migrations_are_recorded_and_idempotent(self):
        with tempfile.TemporaryDirectory() as tmp:
            url = f"sqlite:///{Path(tmp) / 'm.sqlite3'}"
            database = backend_db.Database(url)
            try:
                database.migrate()
                database.migrate()
                versions = [r["version"] for r in database.all("SELECT version FROM schema_migrations ORDER BY version")]
            finally:
                database.close()
        self.assertEqual(versions, sorted({m[0] for m in backend_db.MIGRATIONS}))


@unittest.skipUnless(os.environ.get("SGM_TEST_DATABASE_URL"), "set SGM_TEST_DATABASE_URL to a PostgreSQL URL")
class PostgresTests(unittest.TestCase):
    """Runs the same device flow against PostgreSQL (CI starts a postgres service for it)."""

    def setUp(self):
        os.environ["SGM_DATABASE_URL"] = os.environ["SGM_TEST_DATABASE_URL"]
        with backend_db.connect() as db:
            db.run("DELETE FROM readings")
            db.run("DELETE FROM devices")
        self.client = TestClient(backend_app.app)

    def tearDown(self):
        self.client.close()
        os.environ.pop("SGM_DATABASE_URL", None)

    def test_device_flow_and_duplicates(self):
        created = self.client.post("/api/v1/devices", json={"device_id": "pg-1"}, headers=ADMIN)
        self.assertEqual(created.status_code, 201, created.text)
        key = {"Authorization": f"Bearer {created.json()['device_key']}"}
        first = self.client.post("/api/v1/readings", json=reading("pg-1", 1), headers=key)
        again = self.client.post("/api/v1/readings", json=reading("pg-1", 1), headers=key)
        conflict = self.client.post("/api/v1/readings", json=reading("pg-1", 1, pulses=50), headers=key)
        self.assertEqual((first.status_code, again.status_code, conflict.status_code), (201, 201, 409))
        self.assertTrue(again.json()["duplicate"])
        latest = self.client.get("/api/v1/devices/pg-1/latest", headers=ADMIN)
        self.assertEqual(latest.json()["sequence"], 1)
        report = self.client.get(
            "/api/v1/reports/consumption",
            params={"device_id": "pg-1", "start": "2026-01-01T00:00:00Z", "end": "2026-01-02T00:00:00Z"},
            headers=ADMIN,
        )
        self.assertEqual(report.status_code, 200, report.text)


if __name__ == "__main__":
    unittest.main()
