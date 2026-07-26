"""Idempotent demo seed.

Creates:
  - CA (via the app factory bootstrap)
  - 1 admin / CA operator
  - 1 manager
  - 2 employees
  - A handful of sample requests, some already signed

Run with:    python seed.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

# Allow `python seed.py` from any cwd
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app import create_app
from app.crypto_core.ca import issue_user_certificate
from app.crypto_core.keys import generate_user_keypair, unlock_private_key
from app.crypto_core.signing import sign_payload
from app.extensions import db
from app.models import (
    ApprovalRequest,
    CERT_STATUS_VALID,
    Certificate,
    REQ_STATUS_APPROVED,
    REQ_STATUS_PENDING,
    Signature,
    User,
    utcnow,
)
from app.security import hash_password


DEMO_PASSWORD = "Demo@1234"

DEMO_USERS = [
    {"username": "root", "full_name": "System Administrator", "email": "root@approvetrust.local", "role": "admin"},
    {"username": "ca", "full_name": "Certificate Authority Operator", "email": "ca@approvetrust.local", "role": "ca"},
    {"username": "mira", "full_name": "Mira Patel", "email": "mira@approvetrust.local", "role": "manager"},
    {"username": "alex", "full_name": "Alex Chen", "email": "alex@approvetrust.local", "role": "employee"},
    {"username": "sara", "full_name": "Sara Hassan", "email": "sara@approvetrust.local", "role": "employee"},
]


def ensure_user(app, info: dict) -> User:
    u = User.query.filter_by(username=info["username"]).first()
    if u:
        return u
    kp = generate_user_keypair(DEMO_PASSWORD)
    issued = issue_user_certificate(
        app.config,
        user_public_pem=kp.public_pem,
        user_private_key=kp.private_key,
        common_name=info["username"],
        email=info["email"],
        role=info["role"],
    )
    user = User(
        username=info["username"],
        full_name=info["full_name"],
        email=info["email"],
        role=info["role"],
        password_hash=hash_password(DEMO_PASSWORD),
        public_key_pem=kp.public_pem,
        encrypted_private_key_pem=kp.encrypted_private_pem,
        keystore_salt=kp.salt,
    )
    db.session.add(user)
    db.session.flush()
    cert = Certificate(
        user_id=user.id,
        serial_number=issued.serial_number,
        certificate_pem=issued.certificate_pem,
        issued_at=issued.issued_at,
        expires_at=issued.expires_at,
        status=CERT_STATUS_VALID,
    )
    db.session.add(cert)
    db.session.commit()
    return user


def seed_requests(app, alex: User, sara: User, mira: User) -> None:
    if ApprovalRequest.query.count() > 0:
        return

    samples = [
        {
            "requester": alex,
            "type": "expense",
            "title": "Client lunch — Acme onboarding",
            "details": {"merchant": "Cafe Atlas", "currency": "GBP", "category": "Meals"},
            "amount": 42.50,
            "sign_as": mira,
            "decision": "approved",
            "comment": "Within policy — receipts attached.",
        },
        {
            "requester": sara,
            "type": "leave",
            "title": "Annual leave — 3 days",
            "details": {"start_date": "2026-07-10", "end_date": "2026-07-12", "reason": "Family"},
            "amount": None,
            "sign_as": None,
        },
        {
            "requester": alex,
            "type": "purchase",
            "title": "Replacement laptop charger",
            "details": {"supplier": "Dell", "item": "Type-C 130W", "justification": "Old one failed"},
            "amount": 89.00,
            "sign_as": None,
        },
        {
            "requester": sara,
            "type": "travel",
            "title": "Conference travel — InfoSec Europe",
            "details": {"destination": "London", "start_date": "2026-09-02", "end_date": "2026-09-04", "purpose": "Talk"},
            "amount": 480.00,
            "sign_as": mira,
            "decision": "approved",
            "comment": "Approved. Book economy class.",
        },
        {
            "requester": alex,
            "type": "overtime",
            "title": "Friday on-call shift",
            "details": {"date": "2026-06-19", "hours": "6", "reason": "Production rollout"},
            "amount": None,
            "sign_as": None,
        },
    ]

    for s in samples:
        r = ApprovalRequest(
            requester_id=s["requester"].id,
            type=s["type"],
            title=s["title"],
            details_json=json.dumps(s["details"], sort_keys=True),
            amount=s["amount"],
            status=REQ_STATUS_PENDING,
        )
        db.session.add(r)
        db.session.flush()

        if s["sign_as"]:
            signer: User = s["sign_as"]
            cert = signer.active_certificate()
            assert cert
            payload = {
                "purpose": "approval.decision",
                "request_id": r.id,
                "request_type": r.type,
                "request_title": r.title,
                "request_amount": r.amount,
                "requester_id": r.requester_id,
                "decision": s["decision"],
                "comment": s.get("comment"),
                "signer_id": signer.id,
                "signer_username": signer.username,
                "signer_cert_serial": cert.serial_number,
                "signed_at": utcnow().isoformat() + "Z",
            }
            priv = unlock_private_key(signer.encrypted_private_key_pem, signer.keystore_salt, DEMO_PASSWORD)
            sig_b64, canonical = sign_payload(priv, payload)
            db.session.add(
                Signature(
                    request_id=r.id,
                    signer_id=signer.id,
                    decision=s["decision"],
                    signature_b64=sig_b64,
                    signed_payload=canonical,
                    signer_cert_serial=cert.serial_number,
                    comment=s.get("comment"),
                )
            )
            r.status = REQ_STATUS_APPROVED

    db.session.commit()


def main() -> None:
    app = create_app()
    with app.app_context():
        users = {info["username"]: ensure_user(app, info) for info in DEMO_USERS}
        seed_requests(app, users["alex"], users["sara"], users["mira"])

    print("=" * 60)
    print("ApproveTrust demo seed complete.")
    print("=" * 60)
    print(f"All demo accounts use the password: {DEMO_PASSWORD}")
    print()
    print(f"{'Username':<10} {'Role':<10} {'Name'}")
    for info in DEMO_USERS:
        print(f"{info['username']:<10} {info['role']:<10} {info['full_name']}")
    print()
    print("Frontend:  http://localhost:5173")
    print("Backend:   http://localhost:5000")


if __name__ == "__main__":
    main()
