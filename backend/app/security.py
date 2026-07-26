"""Login-password hashing + session helpers.

Login password is hashed with Argon2id (separate concern from the
keystore key, which uses scrypt). The two never share a derived value.
"""

from __future__ import annotations

from functools import wraps
from typing import Iterable

from argon2 import PasswordHasher
from argon2.exceptions import VerifyMismatchError
from flask import g, jsonify, request, session

from app.extensions import db
from app.models import AuditLog, User

_hasher = PasswordHasher()


def hash_password(password: str) -> str:
    return _hasher.hash(password)


def verify_password(stored_hash: str, password: str) -> bool:
    try:
        _hasher.verify(stored_hash, password)
        return True
    except VerifyMismatchError:
        return False


# Session ------------------------------------------------------------------

SESSION_USER_KEY = "user_id"
SESSION_CHALLENGE_KEY = "challenge_id"


def current_user() -> User | None:
    uid = session.get(SESSION_USER_KEY)
    if not uid:
        return None
    return db.session.get(User, uid)


def login_required(fn):
    @wraps(fn)
    def wrapper(*args, **kwargs):
        user = current_user()
        if user is None:
            return jsonify({"error": "unauthenticated"}), 401
        g.user = user
        return fn(*args, **kwargs)

    return wrapper


def role_required(roles: Iterable[str]):
    role_set = set(roles)

    def decorator(fn):
        @wraps(fn)
        def wrapper(*args, **kwargs):
            user = current_user()
            if user is None:
                return jsonify({"error": "unauthenticated"}), 401
            if user.role not in role_set:
                return jsonify({"error": "forbidden", "required_roles": list(role_set)}), 403
            g.user = user
            return fn(*args, **kwargs)

        return wrapper

    return decorator


# Audit --------------------------------------------------------------------

def audit(action: str, target: str | None = None, detail: str | None = None,
          actor_id: int | None = None) -> None:
    """Append-only event log. Failures here must never break business flow."""
    try:
        entry = AuditLog(
            actor_id=actor_id if actor_id is not None else session.get(SESSION_USER_KEY),
            action=action,
            target=target,
            ip=request.remote_addr if request else None,
            detail=detail,
        )
        db.session.add(entry)
        db.session.commit()
    except Exception:
        db.session.rollback()
