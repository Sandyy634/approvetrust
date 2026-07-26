"""Read-only certificate endpoints (UI viewer + verifier helpers)."""

from __future__ import annotations

from cryptography import x509
from flask import Blueprint, g, jsonify

from app.crypto_core.keys import public_key_fingerprint
from app.crypto_core.signing import public_key_from_certificate
from app.extensions import db
from app.models import Certificate
from app.security import login_required

bp = Blueprint("certificates", __name__)


def _cert_summary(cert: Certificate) -> dict:
    raw = bytes(cert.certificate_pem)
    parsed = x509.load_pem_x509_certificate(raw)
    pub_pem = public_key_from_certificate(raw)
    subject = {
        attr.oid._name: attr.value for attr in parsed.subject  # noqa: SLF001
    }
    issuer = {
        attr.oid._name: attr.value for attr in parsed.issuer  # noqa: SLF001
    }
    return {
        **cert.to_dict(),
        "subject": subject,
        "issuer": issuer,
        "public_key_fingerprint": public_key_fingerprint(pub_pem),
        "certificate_pem": raw.decode("utf-8"),
        "user": {
            "id": cert.user.id,
            "username": cert.user.username,
            "full_name": cert.user.full_name,
            "role": cert.user.role,
        },
    }


@bp.get("/mine")
@login_required
def my_certificate():
    cert = g.user.active_certificate()
    if not cert:
        return jsonify({"certificate": None}), 200
    return jsonify({"certificate": _cert_summary(cert)})


@bp.get("/<int:cert_id>")
@login_required
def get_cert(cert_id: int):
    cert = db.session.get(Certificate, cert_id)
    if not cert:
        return jsonify({"error": "not_found"}), 404
    return jsonify({"certificate": _cert_summary(cert)})
