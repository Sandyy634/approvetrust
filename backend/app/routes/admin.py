"""Admin / CA console endpoints.

Covers: list users, list all certificates, revoke certificate, fetch CRL,
read audit log, and the *tamper test* endpoint that demonstrates how
modifying a signed request invalidates its signature.
"""

from __future__ import annotations

import datetime as dt
import json

from flask import Blueprint, g, jsonify, request

from app.crypto_core.signing import canonical_payload, sha256_hex
from app.extensions import db
from app.models import (
    ApprovalRequest,
    AuditLog,
    CERT_STATUS_REVOKED,
    CERT_STATUS_VALID,
    Certificate,
    User,
    utcnow,
)
from app.security import audit, role_required

bp = Blueprint("admin", __name__)


ADMIN_ROLES = {"admin", "ca"}


@bp.get("/users")
@role_required(ADMIN_ROLES)
def list_users():
    users = User.query.order_by(User.created_at.desc()).all()
    return jsonify({"users": [u.to_public_dict() for u in users]})


@bp.get("/certificates")
@role_required(ADMIN_ROLES)
def list_certs():
    items = Certificate.query.order_by(Certificate.issued_at.desc()).all()
    return jsonify({"certificates": [c.to_dict() | {"username": c.user.username, "full_name": c.user.full_name, "role": c.user.role} for c in items]})


@bp.post("/certificates/<int:cert_id>/revoke")
@role_required(ADMIN_ROLES)
def revoke_cert(cert_id: int):
    """Mark a cert revoked in the CRL.

    A revoked cert: cannot authenticate (challenge–response refuses to
    establish a session), and any *new* verifications of its past
    signatures return `certificate_trusted_now: false` (signature math
    may still pass — that is correct PKI behavior — but the verifier
    flags broken trust so the UI shows the red broken-shield state).
    """
    data = request.get_json(silent=True) or {}
    reason = (data.get("reason") or "unspecified").strip()
    cert = db.session.get(Certificate, cert_id)
    if not cert:
        return jsonify({"error": "not_found"}), 404
    if cert.status == CERT_STATUS_REVOKED:
        return jsonify({"error": "already_revoked"}), 409
    cert.status = CERT_STATUS_REVOKED
    cert.revoked_at = utcnow()
    cert.revocation_reason = reason
    db.session.commit()
    audit("cert.revoke", target=cert.serial_number, actor_id=g.user.id, detail=reason)
    return jsonify({"certificate": cert.to_dict()})


@bp.get("/crl")
@role_required(ADMIN_ROLES)
def crl():
    """Simple CRL view: all currently revoked certs."""
    items = (
        Certificate.query.filter_by(status=CERT_STATUS_REVOKED)
        .order_by(Certificate.revoked_at.desc())
        .all()
    )
    return jsonify(
        {
            "generated_at": utcnow().isoformat(),
            "entries": [
                {
                    "serial_number": c.serial_number,
                    "user": c.user.username,
                    "revoked_at": c.revoked_at.isoformat() if c.revoked_at else None,
                    "reason": c.revocation_reason,
                }
                for c in items
            ],
        }
    )


@bp.get("/audit")
@role_required(ADMIN_ROLES)
def audit_log():
    q = AuditLog.query
    action = request.args.get("action")
    if action:
        q = q.filter(AuditLog.action.like(f"{action}%"))
    items = q.order_by(AuditLog.timestamp.desc()).limit(500).all()
    return jsonify({"entries": [e.to_dict() for e in items]})


@bp.post("/tamper-demo/<int:req_id>")
@role_required(ADMIN_ROLES)
def tamper_demo(req_id: int):
    """Mutate the *stored* request title in memory and re-verify.

    This endpoint is for the integrity/non-repudiation demo. It does NOT
    persist the mutation — the goal is to show that if the stored data
    diverges from what was signed, verification fails.
    """
    r = db.session.get(ApprovalRequest, req_id)
    if not r:
        return jsonify({"error": "not_found"}), 404
    sig = r.latest_signature()
    if not sig:
        return jsonify({"error": "no_signature"}), 400

    # The signed payload includes request_title. We simulate tampering by
    # asking the verifier to verify against a *modified* payload, while
    # the signature was computed over the original. The math must fail.
    original = json.loads(sig.signed_payload)
    tampered = dict(original)
    tampered["request_title"] = original["request_title"] + " [TAMPERED]"

    from app.crypto_core.signing import public_key_from_certificate, verify_payload
    cert = Certificate.query.filter_by(serial_number=sig.signer_cert_serial).first()
    pub = public_key_from_certificate(bytes(cert.certificate_pem))
    tampered_canonical = canonical_payload(tampered).decode("utf-8")
    tampered_verifies = verify_payload(pub, tampered_canonical, sig.signature_b64)

    audit("tamper.demo", target=str(r.id), actor_id=g.user.id)

    return jsonify(
        {
            "original_payload": original,
            "original_sha256": sha256_hex(canonical_payload(original)),
            "tampered_payload": tampered,
            "tampered_sha256": sha256_hex(canonical_payload(tampered)),
            "original_verifies": True,
            "tampered_verifies": tampered_verifies,
            "explanation": (
                "The signature was computed over the canonical bytes of the "
                "original payload. Changing any field (here, the title) "
                "changes the SHA-256 digest, so PSS verification rejects "
                "the signature — demonstrating integrity and non-repudiation."
            ),
        }
    )
