"""End-to-end auth flow + revocation enforcement via the HTTP layer."""

from __future__ import annotations


def _register(client, username="alice", role="employee", password="p4ssw0rd!"):
    return client.post(
        "/api/auth/register",
        json={
            "username": username,
            "full_name": username.title(),
            "email": f"{username}@example.com",
            "role": role,
            "password": password,
        },
    )


def _login(client, username, password):
    ch = client.post("/api/auth/challenge", json={"username": username})
    assert ch.status_code == 200
    return client.post(
        "/api/auth/login", json={"username": username, "password": password}
    )


def test_register_then_login_challenge_response(client):
    r = _register(client)
    assert r.status_code == 201, r.get_json()

    login = _login(client, "alice", "p4ssw0rd!")
    assert login.status_code == 200, login.get_json()
    body = login.get_json()
    assert body["verified"] is True
    assert body["user"]["username"] == "alice"


def test_nonce_single_use(client):
    _register(client)
    client.post("/api/auth/challenge", json={"username": "alice"})
    a = client.post("/api/auth/login", json={"username": "alice", "password": "p4ssw0rd!"})
    assert a.status_code == 200
    # Replay attempt (no fresh challenge)
    b = client.post("/api/auth/login", json={"username": "alice", "password": "p4ssw0rd!"})
    assert b.status_code in (400, 401)


def test_wrong_password_rejected(client):
    _register(client)
    client.post("/api/auth/challenge", json={"username": "alice"})
    r = client.post("/api/auth/login", json={"username": "alice", "password": "WRONG"})
    assert r.status_code == 401


def test_revoked_cert_cannot_login(client):
    # Make an admin + a target user
    _register(client, "root", role="admin", password="p4ssw0rd!")
    _register(client, "alice")

    # Login as admin
    client.post("/api/auth/challenge", json={"username": "root"})
    r = client.post("/api/auth/login", json={"username": "root", "password": "p4ssw0rd!"})
    assert r.status_code == 200

    certs = client.get("/api/admin/certificates").get_json()["certificates"]
    alice_cert = next(c for c in certs if c["username"] == "alice")

    rv = client.post(
        f"/api/admin/certificates/{alice_cert['id']}/revoke",
        json={"reason": "compromised"},
    )
    assert rv.status_code == 200
    assert rv.get_json()["certificate"]["status"] == "revoked"

    # log admin out, try alice
    client.post("/api/auth/logout")
    client.post("/api/auth/challenge", json={"username": "alice"})
    bad = client.post(
        "/api/auth/login", json={"username": "alice", "password": "p4ssw0rd!"}
    )
    assert bad.status_code == 403
    assert bad.get_json()["error"] == "certificate_invalid"
