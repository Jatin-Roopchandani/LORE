"""Tests for Settings -> Logs: storage, redaction, API/EPUB/auth capture, and scoping."""
from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from lore.auth.passwords import hash_password
from lore.central import logs as log_store
from lore.central.models import User
from lore.config import LoreConfig
from lore.web.app import create_app
from tests.auth_fixtures import FAKE_KEY, make_app, make_settings, sign_in
from tests.central_fixtures import central_sessions


def _local_config(tmp_path: Path) -> LoreConfig:
    data = tmp_path / "data"
    data.mkdir(parents=True, exist_ok=True)
    return LoreConfig(data_dir=data)


def test_log_redaction_strips_keys_and_secret_fields(tmp_path: Path) -> None:
    sessions, _ = central_sessions(tmp_path, users=("alice",))
    log_store.record(
        sessions,
        level="error",
        category="api",
        source="test",
        message=f"Failed with key {FAKE_KEY} and ?token=supersecret123",
        detail={
            "password": "my-secret-password",
            "api_key": FAKE_KEY,
            "nested": {"token": "tok_123", "safe": "ok"},
            "raw": f"sk-ant-api03-abcdefghijklmnop123456",
        },
        user_id="alice",
    )
    with sessions() as db:
        rows, has_more = log_store.list_logs(db)
        assert not has_more
        assert len(rows) == 1
        row = rows[0]
        assert FAKE_KEY not in row.message
        assert "supersecret123" not in row.message
        assert "[redacted key]" in row.message
        assert row.detail["password"] == "[redacted]"
        assert row.detail["api_key"] == "[redacted]"
        assert row.detail["nested"]["token"] == "[redacted]"
        assert row.detail["nested"]["safe"] == "ok"
        assert "sk-ant-" not in row.detail["raw"]


def test_local_mode_captures_api_results_errors_and_epub_errors(tmp_path: Path) -> None:
    cfg = _local_config(tmp_path)
    app = create_app(cfg, multi_user=False)
    client = TestClient(app)

    # 1. Successful API call
    r = client.get("/api/worlds")
    assert r.status_code == 200

    # 2. Failed API call (unknown book delete -> 404)
    r = client.delete("/api/books/does-not-exist")
    assert r.status_code == 404

    # 3. Failed EPUB upload (not a valid EPUB magic header)
    r = client.post(
        "/api/books/upload",
        files={"file": ("broken.epub", b"not-a-zip-epub", "application/epub+zip")},
    )
    assert r.status_code == 400

    # 4. Read logs; `/api/logs` itself must not log itself.
    resp = client.get("/api/logs")
    assert resp.status_code == 200
    body = resp.json()
    assert body["scope"] == "all"
    entries = body["logs"]
    assert all(e.get("detail", {}).get("path") != "/api/logs" for e in entries if e.get("detail"))

    # EPUB error captured under category="epub", level="error"
    epub_resp = client.get("/api/logs", params={"category": "epub", "level": "error"})
    assert epub_resp.status_code == 200
    epub_logs = epub_resp.json()["logs"]
    assert any("broken.epub" in e["message"] and e["source"] == "upload" for e in epub_logs)

    # API result captured under category="api"
    api_resp = client.get("/api/logs", params={"category": "api"})
    assert api_resp.status_code == 200
    assert any("/api/worlds" in e["message"] for e in api_resp.json()["logs"])

    # Search filter works
    q_resp = client.get("/api/logs", params={"q": "broken.epub"})
    assert q_resp.status_code == 200
    assert len(q_resp.json()["logs"]) >= 1

    # Clear logs works
    cleared = client.delete("/api/logs")
    assert cleared.status_code == 200
    assert cleared.json()["cleared"] >= 3
    assert client.get("/api/logs").json()["logs"] == []


def test_multi_mode_scoping_admin_vs_user_and_login_errors(tmp_path: Path) -> None:
    sessions, _ = central_sessions(tmp_path, users=("admin_u", "alice", "bob"))
    with sessions() as db:
        admin_row = db.get(User, "admin_u")
        admin_row.role = "admin"
        alice_row = db.get(User, "alice")
        alice_row.password_hash = hash_password("correct-horse-battery")
        db.commit()

    root = _local_config(tmp_path)
    app = make_app(root, sessions, selfhost=True, auth=make_settings(selfhost=True))

    # Signed-out client cannot read logs
    anon = TestClient(app)
    assert anon.get("/api/logs").status_code == 401

    # Failed password login is logged under auth/error (and never stores the password)
    bad = anon.post("/auth/password", json={"email": "alice@example.org", "password": "wrong-password-123"})
    assert bad.status_code == 401

    # Add a sensitive system log & a log belonging to bob
    log_store.record(sessions, level="error", category="system", source="lore.web",
                     message="Crash at /secret/server/path/app.py for bob", user_id="bob")
    log_store.record(sessions, level="error", category="api", source="ask",
                     message="Error at /var/data/file.py for alice", user_id="alice")

    # Alice (regular user): sees only her own logs, with server paths scrubbed
    alice_client = sign_in(app, sessions, "alice")
    alice_res = alice_client.get("/api/logs")
    assert alice_res.status_code == 200
    alice_body = alice_res.json()
    assert alice_body["scope"] == "user"
    messages = [e["message"] for e in alice_body["logs"]]
    assert any("Password sign-in failed" in m for m in messages)
    assert not any("wrong-password-123" in m for m in messages)
    assert not any("for bob" in m for m in messages)
    assert all("/var/data/file.py" not in m for m in messages)

    # Admin: sees all logs across users (still never passwords)
    admin_client = sign_in(app, sessions, "admin_u")
    admin_res = admin_client.get("/api/logs")
    assert admin_res.status_code == 200
    admin_body = admin_res.json()
    assert admin_body["scope"] == "all"
    admin_msgs = [e["message"] for e in admin_body["logs"]]
    assert any("for bob" in m for m in admin_msgs)
    assert any("Password sign-in failed" in m for m in admin_msgs)
    assert not any("wrong-password-123" in m for m in admin_msgs)
