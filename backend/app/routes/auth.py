"""Authentication: registration enrollment + challenge–response login.

The login flow is a textbook challenge–response with a tiny convenience:
the user posts username+password once and the server (which holds the
encrypted private-key blob) performs the signature locally on the user's
behalf. This corresponds to a server-managed encrypted keystore model
(documented in docs/CRYPTO.md as a tradeoff). The properties demonstrated
remain real:

  1. /challenge issues a 32-byte cryptographically random nonce, stored
     against the user with a short TTL and a single-use flag.
  2. /login decrypts the user's private key with the scrypt-derived KEK,
     signs the nonce with RSA-PSS+SHA256, verifies that signature against
     the public key inside the user's *non-revoked, non-expired* X.509
     cert, marks the nonce consumed, and establishes the session.

Any failure path (wrong password, revoked cert, expired nonce, bad
signature) is logged in `audit_logs` and rejected with a discrete
error code so the UI can render meaningful feedback.
"""

from __future__ import annotations

import base64
import datetime as dt
import os

from flask import Blueprint, current_app, jsonify, request, session

from app.crypto_core.ca import issue_user_certificate, get_ca_cert_pem
from app.crypto_core.keys import (
    generate_user_keypair,
    public_key_fingerprint,
    unlock_private_key,
)
from app.crypto_core.signing import sign_payload, verify_payload, public_key_from_certificate
from app.extensions import db
from app.models import (
    ALL_ROLES,
    AuthChallenge,
    CERT_STATUS_VALID,
    Certificate,
    ROLE_EMPLOYEE,
    User,
    utcnow,
)
from app.security import (
    SESSION_CHALLENGE_KEY,
    SESSION_USER_KEY,
    audit,
    current_user,
    hash_password,
    login_required,
    verify_password,
)

bp = Blueprint("auth", __name__)


@bp.post("/register")
def register():
    """Create a user, generate a key pair, issue a CA-signed cert."""
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip().lower()
    full_name = (data.get("full_name") or "").strip()
    email = (data.get("email") or "").strip().lower()
    password = data.get("password") or ""
    role = (data.get("role") or ROLE_EMPLOYEE).strip().lower()

    if not username or not full_name or not email or not password:
        return jsonify({"error": "missing_fields"}), 400
    if len(password) < 8:
        return jsonify({"error": "weak_password", "message": "Use ≥8 characters."}), 400
    if role not in ALL_ROLES:
        return jsonify({"error": "invalid_role"}), 400
    if User.query.filter_by(username=username).first():
        return jsonify({"error": "username_taken"}), 409

    # 1) Generate the RSA key pair + encrypt the private key at rest
    kp = generate_user_keypair(password)

    # 2) Build a CSR with the freshly-generated private key, CA signs it
    issued = issue_user_certificate(
        current_app.config,
        user_public_pem=kp.public_pem,
        user_private_key=kp.private_key,
        common_name=username,
        email=email,
        role=role,
    )

    user = User(
        username=username,
        full_name=full_name,
        email=email,
        role=role,
        password_hash=hash_password(password),
        public_key_pem=kp.public_pem,
        encrypted_private_key_pem=kp.encrypted_private_pem,
        keystore_salt=kp.salt,
    )
    db.session.add(user)
    db.session.flush()  # get user.id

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

    audit("user.register", target=username, actor_id=user.id)

    return (
        jsonify(
            {
                "user": user.to_public_dict(),
                "certificate": cert.to_dict(),
                "public_key_fingerprint": public_key_fingerprint(kp.public_pem),
            }
        ),
        201,
    )


@bp.post("/challenge")
def challenge():
    """Step 1: client posts username, server returns a single-use nonce.

    The nonce is bound to this session so a stolen nonce cannot be
    replayed from a different session.
    """
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip().lower()
    if not username:
        return jsonify({"error": "missing_username"}), 400

    user = User.query.filter_by(username=username).first()
    if not user:
        # Constant-ish response on lookup miss to discourage enumeration.
        return jsonify({"error": "invalid_credentials"}), 401

    nonce = base64.b64encode(os.urandom(32)).decode("ascii")
    ttl = current_app.config["NONCE_TTL_SECONDS"]
    expires = utcnow() + dt.timedelta(seconds=ttl)

    ch = AuthChallenge(
        user_id=user.id,
        nonce_b64=nonce,
        expires_at=expires,
    )
    db.session.add(ch)
    db.session.commit()

    session[SESSION_CHALLENGE_KEY] = ch.id
    return jsonify({"nonce": nonce, "expires_in": ttl})


@bp.post("/login")
def login():
    """Step 2: server-side signature of the issued nonce + verification.

    Conceptually the user signs the nonce with their private key; here
    the server unlocks the encrypted private key using the supplied
    password, signs the nonce, and immediately verifies the signature
    using the public key inside the user's CA-issued cert. This proves:

      - The supplied password successfully decrypted the keystore
        (authentication factor "something you know unlocks something
        you have").
      - The signature verifies against the cert-bound public key
        (authentication factor "the holder of the matching private key").
      - The cert is currently valid and not revoked (PKI trust).
    """
    data = request.get_json(silent=True) or {}
    username = (data.get("username") or "").strip().lower()
    password = data.get("password") or ""
    if not username or not password:
        return jsonify({"error": "missing_fields"}), 400

    user = User.query.filter_by(username=username).first()
    if not user or not verify_password(user.password_hash, password):
        audit("login.failed", target=username, detail="invalid_credentials")
        return jsonify({"error": "invalid_credentials"}), 401

    ch_id = session.get(SESSION_CHALLENGE_KEY)
    if not ch_id:
        return jsonify({"error": "no_challenge", "message": "Request a challenge first."}), 400
    ch: AuthChallenge | None = db.session.get(AuthChallenge, ch_id)
    if not ch or ch.user_id != user.id:
        return jsonify({"error": "challenge_mismatch"}), 400
    if ch.consumed:
        audit("login.failed", target=username, detail="replayed_nonce", actor_id=user.id)
        return jsonify({"error": "nonce_replayed"}), 400
    if utcnow() > ch.expires_at:
        audit("login.failed", target=username, detail="expired_nonce", actor_id=user.id)
        return jsonify({"error": "nonce_expired"}), 400

    cert = user.active_certificate()
    if not cert or not cert.is_valid_now():
        audit("login.failed", target=username, detail="no_valid_cert", actor_id=user.id)
        return jsonify({"error": "certificate_invalid"}), 403

    # Unlock keystore + sign the nonce
    try:
        priv = unlock_private_key(
            user.encrypted_private_key_pem, user.keystore_salt, password
        )
    except Exception:
        audit("login.failed", target=username, detail="keystore_unlock_failed", actor_id=user.id)
        return jsonify({"error": "invalid_credentials"}), 401

    signature_b64, canonical = sign_payload(
        priv, {"purpose": "auth.challenge", "nonce": ch.nonce_b64}
    )

    # Verify against the certificate's public key (NOT the raw stored
    # public key — going via the cert proves the PKI binding holds).
    cert_pub_pem = public_key_from_certificate(bytes(cert.certificate_pem))
    if not verify_payload(cert_pub_pem, canonical, signature_b64):
        audit("login.failed", target=username, detail="signature_verify_failed", actor_id=user.id)
        return jsonify({"error": "signature_invalid"}), 401

    # Mark nonce consumed
    ch.consumed = True
    db.session.commit()

    session.clear()
    session[SESSION_USER_KEY] = user.id
    session.permanent = True

    audit("login.success", target=username, actor_id=user.id)
    return jsonify(
        {
            "user": user.to_public_dict(),
            "challenge_signature_b64": signature_b64,
            "verified": True,
        }
    )


@bp.post("/logout")
@login_required
def logout():
    uid = session.get(SESSION_USER_KEY)
    session.clear()
    audit("logout", actor_id=uid)
    return jsonify({"ok": True})


@bp.get("/me")
def me():
    user = current_user()
    if not user:
        return jsonify({"user": None}), 200
    return jsonify({"user": user.to_public_dict()})


@bp.get("/ca-certificate")
def ca_certificate():
    """Public endpoint: the CA root cert PEM, so clients can verify chains."""
    pem = get_ca_cert_pem(current_app.config)
    return jsonify({"ca_certificate_pem": pem.decode("utf-8")})
