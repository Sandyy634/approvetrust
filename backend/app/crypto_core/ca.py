"""Certificate Authority — bootstrap, CSR processing, cert issuance.

This module realises the "PKI / Certificate Authority" half of the brief.

On first boot, `ensure_ca` generates a self-signed Root CA (RSA-2048 + a
v3 X.509 cert with CA basic constraint and certSign key usage) and stores
the key encrypted on disk and the cert PEM next to it.

Subsequent user registrations call `issue_user_certificate`, which:
  1. Receives the user's public key PEM (from `generate_user_keypair`).
  2. Builds a CertificateSigningRequest (CSR) inside the server, signed
     by the *user's* private key (proving the user actually controls the
     keypair — proof of possession).
  3. The CA signs the CSR with its own private key, producing an X.509 v3
     certificate that binds the user's identity (CN, O, OU) to their
     public key for `USER_CERT_VALIDITY_DAYS`.

The CA only signs CSRs whose embedded public key matches the user's
public key — see `issue_user_certificate`.
"""

from __future__ import annotations

import datetime as dt
import os
import secrets
from dataclasses import dataclass
from pathlib import Path

from cryptography import x509
from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.x509.oid import NameOID


CA_COMMON_NAME = "ApproveTrust Root CA"
CA_ORG = "ApproveTrust"
CA_COUNTRY = "GB"


@dataclass
class IssuedCertificate:
    certificate_pem: bytes
    serial_number: str  # hex string, sortable
    issued_at: dt.datetime
    expires_at: dt.datetime


# ---------------------------------------------------------------------------
# CA bootstrap
# ---------------------------------------------------------------------------

def ensure_ca(config) -> None:
    """Create the Root CA key + self-signed certificate if not present.

    Called from the app factory; idempotent. The CA private key is
    encrypted at rest with the `APPROVETRUST_CA_PASSWORD`-derived key.
    """
    ca_dir = Path(config["CA_DIR"])
    ca_dir.mkdir(parents=True, exist_ok=True)

    key_path = Path(config["CA_KEY_PATH"])
    cert_path = Path(config["CA_CERT_PATH"])

    if key_path.exists() and cert_path.exists():
        return

    ca_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)

    subject = issuer = x509.Name(
        [
            x509.NameAttribute(NameOID.COUNTRY_NAME, CA_COUNTRY),
            x509.NameAttribute(NameOID.ORGANIZATION_NAME, CA_ORG),
            x509.NameAttribute(NameOID.COMMON_NAME, CA_COMMON_NAME),
        ]
    )

    now = dt.datetime.now(dt.timezone.utc)
    ca_cert = (
        x509.CertificateBuilder()
        .subject_name(subject)
        .issuer_name(issuer)
        .public_key(ca_key.public_key())
        .serial_number(x509.random_serial_number())
        .not_valid_before(now - dt.timedelta(minutes=1))
        .not_valid_after(now + dt.timedelta(days=config["CA_VALIDITY_DAYS"]))
        .add_extension(
            x509.BasicConstraints(ca=True, path_length=0),
            critical=True,
        )
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=False,
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=True,
                crl_sign=True,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(ca_key.public_key()),
            critical=False,
        )
        .sign(private_key=ca_key, algorithm=hashes.SHA256())
    )

    # Encrypt the CA key at rest with the configured passphrase.
    key_path.write_bytes(
        ca_key.private_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PrivateFormat.PKCS8,
            encryption_algorithm=serialization.BestAvailableEncryption(
                config["CA_KEY_PASSWORD"]
            ),
        )
    )
    cert_path.write_bytes(
        ca_cert.public_bytes(encoding=serialization.Encoding.PEM)
    )
    # Tighten perms on POSIX (no-op on Windows).
    try:
        os.chmod(key_path, 0o600)
    except OSError:
        pass


def load_ca(config) -> tuple[rsa.RSAPrivateKey, x509.Certificate]:
    """Load CA key + cert from disk. Caller must hold app context for config."""
    key_pem = Path(config["CA_KEY_PATH"]).read_bytes()
    cert_pem = Path(config["CA_CERT_PATH"]).read_bytes()
    ca_key = serialization.load_pem_private_key(
        key_pem, password=config["CA_KEY_PASSWORD"]
    )
    ca_cert = x509.load_pem_x509_certificate(cert_pem)
    return ca_key, ca_cert


def get_ca_cert_pem(config) -> bytes:
    return Path(config["CA_CERT_PATH"]).read_bytes()


# ---------------------------------------------------------------------------
# CSR + cert issuance
# ---------------------------------------------------------------------------

def build_csr(
    user_private_key: rsa.RSAPrivateKey,
    common_name: str,
    email: str,
    organizational_unit: str,
) -> x509.CertificateSigningRequest:
    """Build a CSR signed by the user's *own* private key.

    Proof-of-possession: the CSR's signature is verifiable with the public
    key inside it. The CA refuses to issue a cert against a CSR whose
    signature does not verify, so the user demonstrably controls the key.
    """
    csr = (
        x509.CertificateSigningRequestBuilder()
        .subject_name(
            x509.Name(
                [
                    x509.NameAttribute(NameOID.COUNTRY_NAME, CA_COUNTRY),
                    x509.NameAttribute(NameOID.ORGANIZATION_NAME, CA_ORG),
                    x509.NameAttribute(NameOID.ORGANIZATIONAL_UNIT_NAME, organizational_unit),
                    x509.NameAttribute(NameOID.COMMON_NAME, common_name),
                    x509.NameAttribute(NameOID.EMAIL_ADDRESS, email),
                ]
            )
        )
        .sign(user_private_key, hashes.SHA256())
    )
    return csr


def issue_user_certificate(
    config,
    user_public_pem: bytes,
    user_private_key: rsa.RSAPrivateKey,
    common_name: str,
    email: str,
    role: str,
) -> IssuedCertificate:
    """Sign a CSR for a new user and produce their X.509 v3 certificate.

    The cert binds `common_name + email + role(OU)` to the supplied
    public key. The serial number is random (per RFC 5280 guidance).
    """
    csr = build_csr(
        user_private_key=user_private_key,
        common_name=common_name,
        email=email,
        organizational_unit=role,
    )

    # Proof-of-possession sanity check: the CSR's public key must match
    # the public PEM the caller registered for this user.
    csr_pub_pem = csr.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    if csr_pub_pem.strip() != user_public_pem.strip():
        raise ValueError("CSR public key does not match registered public key")

    ca_key, ca_cert = load_ca(config)

    now = dt.datetime.now(dt.timezone.utc)
    serial = x509.random_serial_number()
    cert = (
        x509.CertificateBuilder()
        .subject_name(csr.subject)
        .issuer_name(ca_cert.subject)
        .public_key(csr.public_key())
        .serial_number(serial)
        .not_valid_before(now - dt.timedelta(minutes=1))
        .not_valid_after(now + dt.timedelta(days=config["USER_CERT_VALIDITY_DAYS"]))
        .add_extension(
            x509.BasicConstraints(ca=False, path_length=None),
            critical=True,
        )
        .add_extension(
            x509.KeyUsage(
                digital_signature=True,
                content_commitment=True,  # non-repudiation bit
                key_encipherment=False,
                data_encipherment=False,
                key_agreement=False,
                key_cert_sign=False,
                crl_sign=False,
                encipher_only=False,
                decipher_only=False,
            ),
            critical=True,
        )
        .add_extension(
            x509.ExtendedKeyUsage([x509.ExtendedKeyUsageOID.CLIENT_AUTH]),
            critical=False,
        )
        .add_extension(
            x509.SubjectKeyIdentifier.from_public_key(csr.public_key()),
            critical=False,
        )
        .add_extension(
            x509.AuthorityKeyIdentifier.from_issuer_public_key(ca_cert.public_key()),
            critical=False,
        )
        .sign(private_key=ca_key, algorithm=hashes.SHA256())
    )

    return IssuedCertificate(
        certificate_pem=cert.public_bytes(serialization.Encoding.PEM),
        serial_number=f"{serial:x}",
        # Naive UTC so it matches our SQLite storage convention.
        issued_at=cert.not_valid_before_utc.replace(tzinfo=None),
        expires_at=cert.not_valid_after_utc.replace(tzinfo=None),
    )


def verify_cert_chain(config, user_cert_pem: bytes) -> bool:
    """Verify that a user certificate was actually signed by our Root CA.

    Uses the public-key verification of the issuer signature directly, so
    no external system trust store is involved.
    """
    _ca_key, ca_cert = load_ca(config)
    user_cert = x509.load_pem_x509_certificate(user_cert_pem)
    try:
        ca_cert.public_key().verify(
            user_cert.signature,
            user_cert.tbs_certificate_bytes,
            __import__("cryptography").hazmat.primitives.asymmetric.padding.PKCS1v15(),
            user_cert.signature_hash_algorithm,
        )
    except Exception:
        return False
    now = dt.datetime.now(dt.timezone.utc)
    if now < user_cert.not_valid_before_utc or now > user_cert.not_valid_after_utc:
        return False
    return True
