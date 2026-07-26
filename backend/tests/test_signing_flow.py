"""End-to-end: employee submits a request, manager signs the decision,
verifier confirms — and the tamper endpoint exposes integrity failure."""

from __future__ import annotations


def _register(client, username, role="employee", password="p4ssw0rd!"):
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


def _login(client, username, password="p4ssw0rd!"):
    client.post("/api/auth/challenge", json={"username": username})
    return client.post("/api/auth/login", json={"username": username, "password": password})


def test_approval_signing_and_verification(client):
    _register(client, "alice")
    _register(client, "bob", role="manager")
    _register(client, "root", role="admin")

    assert _login(client, "alice").status_code == 200
    cr = client.post(
        "/api/requests",
        json={
            "type": "expense",
            "title": "Client lunch",
            "details": {"merchant": "Cafe Atlas", "currency": "GBP"},
            "amount": 42.50,
        },
    )
    assert cr.status_code == 201
    req_id = cr.get_json()["request"]["id"]
    client.post("/api/auth/logout")

    assert _login(client, "bob").status_code == 200
    dec = client.post(
        f"/api/requests/{req_id}/decision",
        json={"decision": "approved", "comment": "ok", "password": "p4ssw0rd!"},
    )
    assert dec.status_code == 200, dec.get_json()
    body = dec.get_json()
    assert body["request"]["status"] == "approved"
    assert body["verification"]["verified"] is True
    assert body["verification"]["signature_math_ok"] is True

    # Independent verify endpoint also succeeds
    v = client.get(f"/api/requests/{req_id}/verify")
    assert v.status_code == 200
    assert v.get_json()["verified"] is True
    client.post("/api/auth/logout")

    # Tamper demo (admin)
    assert _login(client, "root").status_code == 200
    t = client.post(f"/api/admin/tamper-demo/{req_id}")
    assert t.status_code == 200
    tb = t.get_json()
    assert tb["original_verifies"] is True
    assert tb["tampered_verifies"] is False
    assert tb["original_sha256"] != tb["tampered_sha256"]


def test_verification_flags_revoked_signer(client):
    _register(client, "alice")
    _register(client, "bob", role="manager")
    _register(client, "root", role="admin")

    _login(client, "alice")
    rid = client.post(
        "/api/requests",
        json={"type": "leave", "title": "Friday off"},
    ).get_json()["request"]["id"]
    client.post("/api/auth/logout")

    _login(client, "bob")
    client.post(
        f"/api/requests/{rid}/decision",
        json={"decision": "approved", "password": "p4ssw0rd!"},
    )
    client.post("/api/auth/logout")

    _login(client, "root")
    certs = client.get("/api/admin/certificates").get_json()["certificates"]
    bob_cert = next(c for c in certs if c["username"] == "bob")
    client.post(
        f"/api/admin/certificates/{bob_cert['id']}/revoke",
        json={"reason": "left the company"},
    )

    # signature math still valid, but trust is broken
    v = client.get(f"/api/requests/{rid}/verify").get_json()
    assert v["signature_math_ok"] is True
    assert v["certificate_trusted_now"] is False
    assert v["verified"] is False
