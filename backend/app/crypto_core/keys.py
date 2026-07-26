"""RSA key generation + encrypted-keystore helpers.

Security properties demonstrated:
  - Authentication & non-repudiation: each user holds their own RSA-2048
    key pair. The private key is the only secret that can produce a valid
    PSS signature; the public key (inside the issued X.509 certificate)
    is what verifiers check against.
  - Key management at rest: private keys are encrypted with
    `BestAvailableEncryption` using a key derived from the user's password
    via scrypt (memory-hard KDF). Plaintext private keys are never written
    to disk or the DB.

The keygen function is wrapped so RSA can later be swapped for ECC P-256
without touching call sites (see `generate_user_keypair`).
"""

from __future__ import annotations

import os
from dataclasses import dataclass

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import rsa
from cryptography.hazmat.primitives.kdf.scrypt import Scrypt


RSA_KEY_SIZE = 2048
RSA_PUBLIC_EXPONENT = 65537

# scrypt parameters: N=2^14 is OWASP's interactive-login recommendation and
# is fast enough for a coursework demo while still memory-hard.
SCRYPT_N = 2 ** 14
SCRYPT_R = 8
SCRYPT_P = 1
SCRYPT_KEY_LEN = 32
SCRYPT_SALT_LEN = 16


@dataclass
class GeneratedKeypair:
    """A freshly generated key pair plus the salt used to encrypt the
    private key. Caller stores `encrypted_private_pem` + `salt` in the DB
    and gives `public_pem` to the CA for inclusion in the issued cert."""

    private_key: rsa.RSAPrivateKey
    public_pem: bytes
    encrypted_private_pem: bytes
    salt: bytes


def _derive_keystore_key(password: str, salt: bytes) -> bytes:
    """Derive a 32-byte symmetric key from a user password via scrypt.

    scrypt is memory-hard, so an attacker who steals the DB cannot
    cheaply brute-force the keystore key on commodity GPUs.
    """
    kdf = Scrypt(
        salt=salt,
        length=SCRYPT_KEY_LEN,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
    )
    return kdf.derive(password.encode("utf-8"))


def generate_user_keypair(password: str) -> GeneratedKeypair:
    """Generate an RSA-2048 key pair and return its encrypted-at-rest form.

    The private key is serialized as PKCS#8 PEM encrypted with the
    `cryptography` library's `BestAvailableEncryption` (AES-256-CBC + HMAC
    in OpenSSL today) using a scrypt-derived passphrase.
    """
    private_key = rsa.generate_private_key(
        public_exponent=RSA_PUBLIC_EXPONENT,
        key_size=RSA_KEY_SIZE,
    )

    salt = os.urandom(SCRYPT_SALT_LEN)
    keystore_key = _derive_keystore_key(password, salt)

    encrypted_private_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.BestAvailableEncryption(keystore_key),
    )

    public_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    return GeneratedKeypair(
        private_key=private_key,
        public_pem=public_pem,
        encrypted_private_pem=encrypted_private_pem,
        salt=salt,
    )


def unlock_private_key(encrypted_pem: bytes, salt: bytes, password: str) -> rsa.RSAPrivateKey:
    """Re-derive the keystore key and decrypt the user's private key.

    Raises `ValueError` on a wrong password (cryptography raises this when
    the PEM cannot be decrypted with the supplied passphrase).
    """
    keystore_key = _derive_keystore_key(password, salt)
    return serialization.load_pem_private_key(
        encrypted_pem,
        password=keystore_key,
    )


def public_key_fingerprint(public_pem: bytes) -> str:
    """SHA-256 fingerprint of a SubjectPublicKeyInfo PEM, colon-separated hex.

    Used in the UI's certificate viewer; mirrors `openssl x509 -fingerprint`.
    """
    pub = serialization.load_pem_public_key(public_pem)
    der = pub.public_bytes(
        encoding=serialization.Encoding.DER,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )
    digest = hashes.Hash(hashes.SHA256())
    digest.update(der)
    fp = digest.finalize().hex().upper()
    return ":".join(fp[i : i + 2] for i in range(0, len(fp), 2))
