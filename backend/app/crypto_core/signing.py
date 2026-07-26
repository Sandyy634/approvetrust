"""Digital signatures over canonical payloads.

This module implements *real* digital signatures using RSA-PSS with
SHA-256 — NOT the textbook misconception of "encrypt a hash with the
private key". We call:

    private_key.sign(data, padding.PSS(mgf=MGF1(SHA256), salt_length=DIGEST), SHA256())

and on the verifier side:

    public_key.verify(signature, data, padding.PSS(...), SHA256())

PSS is the modern, IND-CCA-safe RSA signature padding scheme (RFC 8017).
The conceptual story we tell users is unchanged ("the private key signs;
the public key verifies; only the holder of the private key could have
produced this signature"), but the implementation is the correct API.

We sign a *canonical JSON* representation of the payload so that the
verifier and signer agree on the exact bytes that were hashed. Any change
to a field, any reordering, any whitespace change after signing causes
the verifier to recompute a different SHA-256 and reject the signature.
"""

from __future__ import annotations

import base64
import json
from typing import Any

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding, rsa
from cryptography.exceptions import InvalidSignature


def canonical_payload(payload: dict[str, Any]) -> bytes:
    """Stable byte serialization of a payload to be signed/verified.

    Sorted keys, no insignificant whitespace, UTF-8. Any future change to
    the schema is allowed *as long as the signer and verifier agree on this
    function* — that is the whole point of canonicalization.
    """
    return json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def sha256_hex(data: bytes) -> str:
    """SHA-256 hex digest of the canonical payload — handy for UI display."""
    h = hashes.Hash(hashes.SHA256())
    h.update(data)
    return h.finalize().hex()


def sign_payload(private_key: rsa.RSAPrivateKey, payload: dict[str, Any]) -> tuple[str, str]:
    """Sign a payload with RSA-PSS + SHA-256.

    Returns `(signature_b64, payload_canonical_str)` so the caller can
    persist both — the exact bytes that were signed must be stored so the
    verifier can reproduce them later.
    """
    message = canonical_payload(payload)
    signature = private_key.sign(
        message,
        padding.PSS(
            mgf=padding.MGF1(hashes.SHA256()),
            salt_length=padding.PSS.DIGEST_LENGTH,
        ),
        hashes.SHA256(),
    )
    return base64.b64encode(signature).decode("ascii"), message.decode("utf-8")


def verify_payload(
    public_pem: bytes,
    payload_canonical: str,
    signature_b64: str,
) -> bool:
    """Verify a signature against the exact canonical bytes that were signed.

    The verifier re-computes the SHA-256 internally (via the cryptography
    library) and only returns True if PSS verification succeeds. Tamper-
    evidence: any single-byte change to `payload_canonical` will flip the
    hash and cause this to return False.
    """
    pub = serialization.load_pem_public_key(public_pem)
    if not isinstance(pub, rsa.RSAPublicKey):
        raise TypeError("Expected RSA public key")
    try:
        pub.verify(
            base64.b64decode(signature_b64),
            payload_canonical.encode("utf-8"),
            padding.PSS(
                mgf=padding.MGF1(hashes.SHA256()),
                salt_length=padding.PSS.DIGEST_LENGTH,
            ),
            hashes.SHA256(),
        )
        return True
    except InvalidSignature:
        return False


def public_key_from_certificate(cert_pem: bytes) -> bytes:
    """Extract the SubjectPublicKeyInfo PEM from an X.509 cert PEM."""
    from cryptography import x509

    cert = x509.load_pem_x509_certificate(cert_pem)
    return cert.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
