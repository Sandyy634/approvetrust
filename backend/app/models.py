"""SQLAlchemy ORM models for ApproveTrust.

Notes on at-rest crypto:
  - `User.password_hash` is an Argon2id digest of the LOGIN password
    (defends against credential stuffing on the auth surface).
  - `User.encrypted_private_key_pem` + `User.keystore_salt` together encode
    the user's RSA private key encrypted with a *separate* scrypt-derived
    key from the SAME password. This separation is intentional: the login
    secret cannot be replayed against the keystore, and the keystore key
    is never persisted.
"""

from __future__ import annotations

import datetime as dt
import json
from typing import Optional

from sqlalchemy import (
    Column,
    Integer,
    String,
    LargeBinary,
    DateTime,
    Text,
    ForeignKey,
    Boolean,
    Float,
)
from sqlalchemy.orm import relationship

from app.extensions import db


def utcnow() -> dt.datetime:
    # SQLite drops tzinfo on read, so we store naive UTC and treat all
    # timestamps as UTC throughout the codebase.
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)


# Roles --------------------------------------------------------------------
ROLE_EMPLOYEE = "employee"
ROLE_MANAGER = "manager"
ROLE_ADMIN = "admin"
ROLE_CA = "ca"

ALL_ROLES = {ROLE_EMPLOYEE, ROLE_MANAGER, ROLE_ADMIN, ROLE_CA}


class User(db.Model):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    full_name = Column(String(128), nullable=False)
    email = Column(String(128), nullable=False)
    role = Column(String(32), nullable=False, default=ROLE_EMPLOYEE)
    password_hash = Column(String(256), nullable=False)

    public_key_pem = Column(LargeBinary, nullable=False)
    encrypted_private_key_pem = Column(LargeBinary, nullable=False)
    keystore_salt = Column(LargeBinary, nullable=False)

    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    certificates = relationship("Certificate", back_populates="user", cascade="all,delete")
    requests = relationship("ApprovalRequest", back_populates="requester", cascade="all,delete")

    def active_certificate(self) -> Optional["Certificate"]:
        # Most recently issued non-revoked cert.
        for c in sorted(self.certificates, key=lambda c: c.issued_at, reverse=True):
            if c.status == CERT_STATUS_VALID:
                return c
        return None

    def to_public_dict(self) -> dict:
        cert = self.active_certificate()
        return {
            "id": self.id,
            "username": self.username,
            "full_name": self.full_name,
            "email": self.email,
            "role": self.role,
            "created_at": self.created_at.isoformat(),
            "certificate_serial": cert.serial_number if cert else None,
            "certificate_status": cert.status if cert else "none",
        }


# Certificate status -------------------------------------------------------
CERT_STATUS_VALID = "valid"
CERT_STATUS_REVOKED = "revoked"
CERT_STATUS_EXPIRED = "expired"


class Certificate(db.Model):
    __tablename__ = "certificates"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    serial_number = Column(String(64), unique=True, nullable=False, index=True)
    certificate_pem = Column(LargeBinary, nullable=False)
    issued_at = Column(DateTime(timezone=True), nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    status = Column(String(16), nullable=False, default=CERT_STATUS_VALID)
    revoked_at = Column(DateTime(timezone=True), nullable=True)
    revocation_reason = Column(String(256), nullable=True)

    user = relationship("User", back_populates="certificates")

    def is_valid_now(self) -> bool:
        if self.status != CERT_STATUS_VALID:
            return False
        now = utcnow()
        return self.issued_at <= now <= self.expires_at

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "user_id": self.user_id,
            "serial_number": self.serial_number,
            "issued_at": self.issued_at.isoformat(),
            "expires_at": self.expires_at.isoformat(),
            "status": self.status,
            "revoked_at": self.revoked_at.isoformat() if self.revoked_at else None,
            "revocation_reason": self.revocation_reason,
        }


# Requests -----------------------------------------------------------------
REQ_STATUS_PENDING = "pending"
REQ_STATUS_APPROVED = "approved"
REQ_STATUS_REJECTED = "rejected"
REQ_STATUS_CHANGES = "changes_requested"

REQ_TYPES = ("leave", "expense", "purchase", "travel", "overtime")


class ApprovalRequest(db.Model):
    __tablename__ = "requests"

    id = Column(Integer, primary_key=True)
    requester_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    type = Column(String(32), nullable=False)
    title = Column(String(256), nullable=False)
    details_json = Column(Text, nullable=False, default="{}")
    amount = Column(Float, nullable=True)
    status = Column(String(32), nullable=False, default=REQ_STATUS_PENDING)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, nullable=False, onupdate=utcnow)

    requester = relationship("User", back_populates="requests")
    signatures = relationship("Signature", back_populates="request", cascade="all,delete")

    def details(self) -> dict:
        try:
            return json.loads(self.details_json or "{}")
        except json.JSONDecodeError:
            return {}

    def latest_signature(self) -> Optional["Signature"]:
        if not self.signatures:
            return None
        return sorted(self.signatures, key=lambda s: s.signed_at, reverse=True)[0]

    def to_dict(self) -> dict:
        sig = self.latest_signature()
        return {
            "id": self.id,
            "requester": {
                "id": self.requester.id,
                "username": self.requester.username,
                "full_name": self.requester.full_name,
            },
            "type": self.type,
            "title": self.title,
            "details": self.details(),
            "amount": self.amount,
            "status": self.status,
            "created_at": self.created_at.isoformat(),
            "updated_at": self.updated_at.isoformat(),
            "signature": sig.to_dict() if sig else None,
        }


class Signature(db.Model):
    __tablename__ = "signatures"

    id = Column(Integer, primary_key=True)
    request_id = Column(Integer, ForeignKey("requests.id"), nullable=False)
    signer_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    decision = Column(String(32), nullable=False)  # approved/rejected/changes_requested
    signature_b64 = Column(Text, nullable=False)
    signed_payload = Column(Text, nullable=False)  # exact canonical JSON bytes that were signed
    signer_cert_serial = Column(String(64), nullable=False)
    signed_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    comment = Column(Text, nullable=True)

    request = relationship("ApprovalRequest", back_populates="signatures")
    signer = relationship("User")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "decision": self.decision,
            "signer": {
                "id": self.signer.id,
                "username": self.signer.username,
                "full_name": self.signer.full_name,
            },
            "signature_b64": self.signature_b64,
            "signed_payload": self.signed_payload,
            "signer_cert_serial": self.signer_cert_serial,
            "signed_at": self.signed_at.isoformat(),
            "comment": self.comment,
        }


class AuthChallenge(db.Model):
    """Single-use, short-TTL nonce for challenge–response login."""

    __tablename__ = "auth_challenges"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False)
    nonce_b64 = Column(String(128), nullable=False)
    issued_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at = Column(DateTime(timezone=True), nullable=False)
    consumed = Column(Boolean, default=False, nullable=False)


class AuditLog(db.Model):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True)
    actor_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    action = Column(String(64), nullable=False)
    target = Column(String(128), nullable=True)
    ip = Column(String(64), nullable=True)
    timestamp = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    detail = Column(Text, nullable=True)

    actor = relationship("User")

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "actor": (
                {"id": self.actor.id, "username": self.actor.username}
                if self.actor
                else None
            ),
            "action": self.action,
            "target": self.target,
            "ip": self.ip,
            "timestamp": self.timestamp.isoformat(),
            "detail": self.detail,
        }
