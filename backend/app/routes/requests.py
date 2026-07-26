"""Approval requests + digitally-signed decisions.

A manager's approve/reject is a digital signature over a canonical JSON
payload that names the request, the decision, the signer, and a
timestamp. We persist the signature along with the *exact bytes* that
were signed so verification is deterministic forever.
"""

from __future__ import annotations

import datetime as dt
import json

from flask import Blueprint, g, jsonify, request

from app.crypto_core.keys import unlock_private_key
from app.crypto_core.signing import (
    canonical_payload,
    public_key_from_certificate,
    sha256_hex,
    sign_payload,
    verify_payload,
)
from app.extensions import db
from app.models import (
    ApprovalRequest,
    Certificate,
    REQ_STATUS_APPROVED,
    REQ_STATUS_CHANGES,
    REQ_STATUS_PENDING,
    REQ_STATUS_REJECTED,
    REQ_TYPES,
    Signature,
    User,
    utcnow,
)
from app.security import (
    audit,
    current_user,
    login_required,
    role_required,
    verify_password,
)

bp = Blueprint("requests", __name__)


DECISION_TO_STATUS = {
    "approved": REQ_STATUS_APPROVED,
    "rejected": REQ_STATUS_REJECTED,
    "changes_requested": REQ_STATUS_CHANGES,
}


@bp.get("")
@login_required
def list_requests():
    """All requests visible to the current user."""
    user: User = g.user
    q = ApprovalRequest.query
    scope = request.args.get("scope", "auto")
    if scope == "mine" or (scope == "auto" and user.role == "employee"):
        q = q.filter_by(requester_id=user.id)
    elif scope == "pending":
        q = q.filter_by(status=REQ_STATUS_PENDING)
    items = q.order_by(ApprovalRequest.created_at.desc()).all()
    return jsonify({"requests": [r.to_dict() for r in items]})


@bp.get("/<int:req_id>")
@login_required
def get_request(req_id: int):
    r = db.session.get(ApprovalRequest, req_id)
    if not r:
        return jsonify({"error": "not_found"}), 404
    return jsonify({"request": r.to_dict()})


@bp.post("")
@login_required
def create_request():
    data = request.get_json(silent=True) or {}
    type_ = (data.get("type") or "").lower()
    title = (data.get("title") or "").strip()
    details = data.get("details") or {}
    amount = data.get("amount")
    if type_ not in REQ_TYPES:
        return jsonify({"error": "invalid_type", "allowed": list(REQ_TYPES)}), 400
    if not title:
        return jsonify({"error": "missing_title"}), 400

    r = ApprovalRequest(
        requester_id=g.user.id,
        type=type_,
        title=title,
        details_json=json.dumps(details, sort_keys=True),
        amount=float(amount) if amount is not None else None,
        status=REQ_STATUS_PENDING,
    )
    db.session.add(r)
    db.session.commit()
    audit("request.create", target=str(r.id), actor_id=g.user.id, detail=type_)
    return jsonify({"request": r.to_dict()}), 201


@bp.post("/<int:req_id>/decision")
@role_required({"manager", "admin"})
def sign_decision(req_id: int):
    """Manager signs a decision on a request.

    Body: { decision: approved|rejected|changes_requested,
            comment?: str, password: str }
    The password is required because we need to unlock the manager's
    encrypted private key to sign the decision. (See CRYPTO.md.)
    """
    data = request.get_json(silent=True) or {}
    decision = (data.get("decision") or "").lower()
    comment = data.get("comment") or None
    password = data.get("password") or ""
    if decision not in DECISION_TO_STATUS:
        return jsonify({"error": "invalid_decision"}), 400

    manager: User = g.user
    if not verify_password(manager.password_hash, password):
        audit("request.sign.failed", target=str(req_id), detail="bad_password",
              actor_id=manager.id)
        return jsonify({"error": "invalid_credentials"}), 401

    cert = manager.active_certificate()
    if not cert or not cert.is_valid_now():
        return jsonify({"error": "certificate_invalid"}), 403

    r = db.session.get(ApprovalRequest, req_id)
    if not r:
        return jsonify({"error": "not_found"}), 404
    if r.status != REQ_STATUS_PENDING:
        return jsonify({"error": "already_decided", "status": r.status}), 409

    # Build the canonical payload to be signed. Stored verbatim later so
    # any subsequent tampering with the request fields is detectable.
    payload = {
        "purpose": "approval.decision",
        "request_id": r.id,
        "request_type": r.type,
        "request_title": r.title,
        "request_amount": r.amount,
        "requester_id": r.requester_id,
        "decision": decision,
        "comment": comment,
        "signer_id": manager.id,
        "signer_username": manager.username,
        "signer_cert_serial": cert.serial_number,
        "signed_at": dt.datetime.now(dt.timezone.utc).replace(microsecond=0).isoformat(),
    }

    try:
        priv = unlock_private_key(
            manager.encrypted_private_key_pem, manager.keystore_salt, password
        )
    except Exception:
        return jsonify({"error": "keystore_unlock_failed"}), 401

    signature_b64, canonical = sign_payload(priv, payload)

    sig = Signature(
        request_id=r.id,
        signer_id=manager.id,
        decision=decision,
        signature_b64=signature_b64,
        signed_payload=canonical,
        signer_cert_serial=cert.serial_number,
        comment=comment,
    )
    r.status = DECISION_TO_STATUS[decision]
    db.session.add(sig)
    db.session.commit()

    audit(
        "request.sign",
        target=str(r.id),
        actor_id=manager.id,
        detail=f"decision={decision} serial={cert.serial_number}",
    )

    return jsonify({"request": r.to_dict(), "verification": _verify_signature(sig)})


@bp.get("/<int:req_id>/verify")
@login_required
def verify_request_signature(req_id: int):
    """Recompute SHA-256 over the stored canonical payload and verify
    the PSS signature against the signer's CA-issued cert (checking that
    the cert is still valid & not revoked)."""
    r = db.session.get(ApprovalRequest, req_id)
    if not r:
        return jsonify({"error": "not_found"}), 404
    sig = r.latest_signature()
    if not sig:
        return jsonify({"verified": False, "reason": "no_signature"}), 200
    return jsonify(_verify_signature(sig))


def _verify_signature(sig: Signature) -> dict:
    cert: Certificate | None = (
        Certificate.query.filter_by(serial_number=sig.signer_cert_serial).first()
    )
    if not cert:
        return {"verified": False, "reason": "signer_cert_not_found"}

    cert_status = {
        "serial_number": cert.serial_number,
        "status": cert.status,
        "issued_at": cert.issued_at.isoformat(),
        "expires_at": cert.expires_at.isoformat(),
        "revoked_at": cert.revoked_at.isoformat() if cert.revoked_at else None,
    }

    if not cert.is_valid_now():
        # Cert is revoked or expired — still verify the math, but flag
        # the trust failure so the UI can render an explicit warning.
        cert_ok = False
    else:
        cert_ok = True

    cert_pub_pem = public_key_from_certificate(bytes(cert.certificate_pem))
    math_ok = verify_payload(cert_pub_pem, sig.signed_payload, sig.signature_b64)

    payload_hash = sha256_hex(canonical_payload(json.loads(sig.signed_payload)))

    return {
        "verified": bool(math_ok and cert_ok),
        "signature_math_ok": math_ok,
        "certificate_trusted_now": cert_ok,
        "certificate": cert_status,
        "signed_payload": json.loads(sig.signed_payload),
        "payload_sha256": payload_hash,
        "signed_at": sig.signed_at.isoformat(),
        "signer": {
            "id": sig.signer.id,
            "username": sig.signer.username,
            "full_name": sig.signer.full_name,
        },
    }
