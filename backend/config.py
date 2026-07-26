"""Application configuration.

Centralizes runtime configuration. Secrets are environment-derived in
production; sensible dev defaults exist for the coursework demo.
"""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
CA_DIR = BASE_DIR / "ca"
DB_PATH = BASE_DIR / "approvetrust.db"


class Config:
    # Flask session: cookies are httponly + samesite=Lax. In HTTPS demo we
    # set SESSION_COOKIE_SECURE=True via env so the cookie only travels TLS.
    SECRET_KEY = os.environ.get("APPROVETRUST_SECRET", "dev-secret-change-me")
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = "Lax"
    SESSION_COOKIE_SECURE = os.environ.get("APPROVETRUST_HTTPS", "0") == "1"
    PERMANENT_SESSION_LIFETIME = 60 * 60 * 8  # 8 hours

    SQLALCHEMY_DATABASE_URI = f"sqlite:///{DB_PATH}"
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # CA file locations
    CA_DIR = str(CA_DIR)
    CA_KEY_PATH = str(BASE_DIR / "ca" / "ca_key.pem")
    CA_CERT_PATH = str(BASE_DIR / "ca" / "ca_cert.pem")

    # Cert validity (days)
    CA_VALIDITY_DAYS = 365 * 5
    USER_CERT_VALIDITY_DAYS = 365

    # Challenge–response nonce TTL (seconds)
    NONCE_TTL_SECONDS = 120

    # Password used to encrypt the CA private key at rest.
    # In a real deployment this would come from an HSM/KMS. For the coursework
    # demo we derive it from the env so it isn't committed to disk.
    CA_KEY_PASSWORD = os.environ.get(
        "APPROVETRUST_CA_PASSWORD", "ApproveTrust-CA-DemoPassphrase"
    ).encode("utf-8")
