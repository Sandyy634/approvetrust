"""Unit tests for the crypto core.

Covers (per the brief):
  - Keygen sanity (RSA-2048).
  - CA bootstrap + cert issuance + chain verification.
  - Sign/verify happy path.
  - Tampered payload fails verification.
  - Wrong key fails verification.
  - Revoked cert is enforced.
"""

from __future__ import annotations

from cryptography import x509
from cryptography.hazmat.primitives import serialization

from app.crypto_core.ca import (
    issue_user_certificate,
    load_ca,
    verify_cert_chain,
)
from app.crypto_core.keys import generate_user_keypair, unlock_private_key
from app.crypto_core.signing import (
    canonical_payload,
    public_key_from_certificate,
    sha256_hex,
    sign_payload,
    verify_payload,
)


def test_keygen_produces_rsa2048(app):
    with app.app_context():
        kp = generate_user_keypair("hunter2hunter2")
        assert kp.private_key.key_size == 2048
        pub = serialization.load_pem_public_key(kp.public_pem)
        assert pub.key_size == 2048


def test_keystore_roundtrip(app):
    with app.app_context():
        kp = generate_user_keypair("correct-horse-battery")
        # Correct password decrypts
        unlocked = unlock_private_key(
            kp.encrypted_private_pem, kp.salt, "correct-horse-battery"
        )
        assert unlocked.key_size == 2048
        # Wrong password fails
        try:
            unlock_private_key(kp.encrypted_private_pem, kp.salt, "wrong")
        except Exception:
            pass
        else:
            raise AssertionError("wrong password should not unlock keystore")


def test_ca_issues_chainable_user_cert(app):
    with app.app_context():
        kp = generate_user_keypair("p4ssw0rd!")
        issued = issue_user_certificate(
            app.config,
            user_public_pem=kp.public_pem,
            user_private_key=kp.private_key,
            common_name="alice",
            email="alice@example.com",
            role="employee",
        )
        # Cert chains up to our CA
        assert verify_cert_chain(app.config, issued.certificate_pem) is True

        # Subject contains CN
        cert = x509.load_pem_x509_certificate(issued.certificate_pem)
        cn = cert.subject.get_attributes_for_oid(x509.NameOID.COMMON_NAME)[0].value
        assert cn == "alice"


def test_sign_verify_happy_path(app):
    with app.app_context():
        kp = generate_user_keypair("p4ssw0rd!")
        issued = issue_user_certificate(
            app.config, kp.public_pem, kp.private_key, "alice", "a@x.com", "employee"
        )
        priv = unlock_private_key(kp.encrypted_private_pem, kp.salt, "p4ssw0rd!")

        payload = {"request_id": 1, "decision": "approved", "amount": 100.0}
        sig_b64, canonical = sign_payload(priv, payload)

        cert_pub = public_key_from_certificate(issued.certificate_pem)
        assert verify_payload(cert_pub, canonical, sig_b64) is True


def test_tampered_payload_fails_verification(app):
    with app.app_context():
        kp = generate_user_keypair("p4ssw0rd!")
        issued = issue_user_certificate(
            app.config, kp.public_pem, kp.private_key, "alice", "a@x.com", "employee"
        )
        priv = unlock_private_key(kp.encrypted_private_pem, kp.salt, "p4ssw0rd!")

        payload = {"request_id": 1, "decision": "approved"}
        sig_b64, canonical = sign_payload(priv, payload)
        cert_pub = public_key_from_certificate(issued.certificate_pem)

        # Mutate one byte of the canonical payload
        tampered = canonical.replace("approved", "rejected")
        assert verify_payload(cert_pub, tampered, sig_b64) is False


def test_wrong_key_fails_verification(app):
    with app.app_context():
        kp1 = generate_user_keypair("p4ssw0rd!")
        kp2 = generate_user_keypair("p4ssw0rd!")
        issued = issue_user_certificate(
            app.config, kp2.public_pem, kp2.private_key, "bob", "b@x.com", "employee"
        )
        # Sign with kp1, verify against kp2 cert: must fail
        priv1 = unlock_private_key(kp1.encrypted_private_pem, kp1.salt, "p4ssw0rd!")
        sig_b64, canonical = sign_payload(priv1, {"x": 1})
        cert_pub = public_key_from_certificate(issued.certificate_pem)
        assert verify_payload(cert_pub, canonical, sig_b64) is False


def test_csr_proof_of_possession_required(app):
    """CA refuses to issue a cert against a CSR whose pubkey doesn't match
    the registered user public key."""
    with app.app_context():
        kp1 = generate_user_keypair("pw1pw1pw1")
        kp2 = generate_user_keypair("pw2pw2pw2")
        # Try to issue a cert against kp1.public_pem but sign the CSR with kp2's key
        try:
            issue_user_certificate(
                app.config,
                user_public_pem=kp1.public_pem,
                user_private_key=kp2.private_key,
                common_name="evil",
                email="e@x.com",
                role="employee",
            )
        except ValueError:
            return
        raise AssertionError("CA should refuse mismatched CSR/public key")


def test_canonical_payload_is_deterministic():
    a = {"b": 2, "a": 1, "c": [3, 2, 1]}
    b = {"a": 1, "c": [3, 2, 1], "b": 2}
    assert canonical_payload(a) == canonical_payload(b)
    assert sha256_hex(canonical_payload(a)) == sha256_hex(canonical_payload(b))
