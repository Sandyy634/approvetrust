# ApproveTrust — Cryptography deep-dive

This document maps every cryptographic property the project demonstrates to the precise place it lives in the code. Read alongside the source — pointers below are `backend/<path>:<symbol>`.

> **Library choice.** We use only the **`cryptography`** library (≥ 43.x), which delegates to OpenSSL. We never roll our own primitives, never call deprecated `pycrypto`, and never invent paddings or KDFs.

---

## 1. PKI — Public Key Infrastructure

### 1.1 Root Certificate Authority

A self-signed Root CA is generated on the **first** backend boot.

**Code:** `app/crypto_core/ca.py::ensure_ca`

- Generates an **RSA-2048** key pair (`rsa.generate_private_key`, public exponent 65537).
- Builds a v3 X.509 certificate with:
  - `BasicConstraints(ca=True, path_length=0)` (critical) — distinguishes the CA from end-entity certs.
  - `KeyUsage(key_cert_sign=True, crl_sign=True, digital_signature=True)` (critical) — the only key usages a CA should advertise.
  - `SubjectKeyIdentifier` derived from the CA public key (helps chain-building).
- Self-signs the cert with `SHA-256`.
- Writes the **CA private key encrypted at rest** with `BestAvailableEncryption(CA_KEY_PASSWORD)` to `backend/ca/ca_key.pem`.
- Writes the CA cert PEM to `backend/ca/ca_cert.pem`.

The CA private key is **never decrypted unless needed**, and the encryption passphrase comes from the `APPROVETRUST_CA_PASSWORD` env var. In a real deployment this would live in an HSM/KMS; we document the gap honestly in [§5](#a-note-on-the-trust-model).

### 1.2 Issuing user certificates (CSR flow)

**Code:** `app/crypto_core/ca.py::build_csr` and `::issue_user_certificate`

When a user registers (`app/routes/auth.py::register`):

1. We generate the user's RSA-2048 key pair (`crypto_core/keys.py::generate_user_keypair`).
2. We build a **CertificateSigningRequest** signed by the user's *own* private key. The CSR includes the proposed subject (CN=username, OU=role, O=ApproveTrust, plus email).
3. We perform a **proof-of-possession** check: the public key embedded in the CSR must equal the public key we hold for the user. If not, the CA refuses to issue. This is enforced in `issue_user_certificate` and tested in `tests/test_crypto_core.py::test_csr_proof_of_possession_required`.
4. The CA loads its key (decrypting it on demand) and issues a v3 X.509 cert binding the user's identity to their public key:
   - `BasicConstraints(ca=False)` — end-entity.
   - `KeyUsage(digital_signature=True, content_commitment=True)` (critical) — `content_commitment` is the RFC 5280 non-repudiation bit.
   - `ExtendedKeyUsage(CLIENT_AUTH)` — this cert is for client-side authentication.
   - `SubjectKeyIdentifier` / `AuthorityKeyIdentifier` — chain hints.
   - Random serial number (RFC 5280 §4.1.2.2 — should be unpredictable to defeat collision attacks).
   - Validity = `USER_CERT_VALIDITY_DAYS` (one year by default).
5. The issued cert PEM and its serial are saved to the `certificates` table.

You can chain-verify a user cert against the CA at any time:

**Code:** `crypto_core/ca.py::verify_cert_chain` — also exercised by `tests/test_crypto_core.py::test_ca_issues_chainable_user_cert`.

---

## 2. Key management

### 2.1 RSA key generation

**Code:** `app/crypto_core/keys.py::generate_user_keypair`

- Uses `cryptography.hazmat.primitives.asymmetric.rsa.generate_private_key`.
- 2048-bit modulus, public exponent 65537 (industry standard; required by FIPS 186-5 and PKCS#1).
- The function is structured so swapping to ECC (e.g. P-256) is a one-spot change: callers only see the abstract returned object.

### 2.2 Private-key encryption at rest (scrypt KDF + BestAvailableEncryption)

Plaintext private keys are **never** written to disk or the DB.

**Code:** `app/crypto_core/keys.py::_derive_keystore_key` and `generate_user_keypair`

- We generate a **random 16-byte salt** per user.
- We derive a 32-byte KEK with **scrypt** (N=2¹⁴, r=8, p=1) — the OWASP "interactive login" recommendation. scrypt is memory-hard, so commodity-GPU brute force is expensive.
- We serialise the private key as **PKCS#8 PEM** wrapped in `BestAvailableEncryption(KEK)` (OpenSSL today picks AES-256-CBC + HMAC-SHA256).
- We store **only** `(encrypted_private_key_pem, salt)` in `users` — the KEK is never persisted, it is re-derived on every unlock.

On signing, the user's password unlocks the key via `unlock_private_key` (re-derive KEK, decrypt the PEM). Wrong password → `ValueError` (verified in `tests/test_crypto_core.py::test_keystore_roundtrip`).

### 2.3 A separate hash for the login password

The login password is **also** hashed with **Argon2id** for use in `verify_password` (`app/security.py`). The two derivations from the same password serve different purposes and live behind different code paths:

- `password_hash` (Argon2id) → gates access to the auth surface (rate-limited at the app layer).
- scrypt KEK → unlocks the encrypted private key on signing.

A breach of one does not leak the other.

---

## 3. Challenge–response authentication

**Code:** `app/routes/auth.py::challenge`, `::login`

The login ceremony:

1. **Challenge issuance.** `POST /api/auth/challenge { username }` triggers `os.urandom(32)` → base64-encoded **nonce**. A row goes into `auth_challenges` with `expires_at = now + NONCE_TTL_SECONDS (120)`, `consumed = False`, and the row id is stored in the Flask session so the nonce is **session-bound** (a stolen nonce can't be replayed from a different session).
2. **Login.** `POST /api/auth/login { username, password }`:
   - Argon2id verify of password.
   - Lookup of the session-bound challenge; reject if missing, expired, or already consumed.
   - Lookup of the user's *active* (not-revoked, not-expired) certificate (`User.active_certificate` + `Certificate.is_valid_now`). If none, return `certificate_invalid` — this is **revocation enforcement at the front door**.
   - Unlock the encrypted private key (`unlock_private_key`). Wrong password fails here.
   - **Sign the nonce** with RSA-PSS+SHA-256 over a canonical payload `{"purpose": "auth.challenge", "nonce": ...}` (see §4 for why we sign the payload, not the raw nonce — it lets us reuse the same signing primitive everywhere).
   - **Verify the signature** against the **public key inside the user's CA-issued certificate** (`signing.py::public_key_from_certificate`). Verifying against the cert (rather than the raw public key column in the DB) is what binds authentication to the PKI: if you don't have a valid cert, you don't get to log in.
   - Mark the nonce `consumed = True`. Store `user_id` in the session.
3. The frontend shows a tiny stepper while this happens so the grader can *see* the ceremony (`frontend/src/pages/Login.tsx`).

Failure paths are all logged to `audit_logs` (`security.py::audit`) with discrete error codes and surfaced in the UI.

---

## 4. Digital signatures on approval decisions

### 4.1 Signing model (the brief vs. reality)

The coursework brief informally says *"encrypt the hash with the private key"*. **We do not do that.** Textbook "RSA encryption of a hash with the private key" is unpadded `m^d mod n` and is known to be insecure (Bleichenbacher-style attacks, malleability, no domain separation). It is also not what the `cryptography` library exposes — the API for that wouldn't even verify correctly.

What we actually do, and what every serious system does:

**RSA-PSS over SHA-256.**

```python
signature = private_key.sign(
    canonical_payload,
    padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.DIGEST_LENGTH),
    hashes.SHA256(),
)
```

```python
public_key.verify(
    signature,
    canonical_payload,
    padding.PSS(mgf=padding.MGF1(hashes.SHA256()), salt_length=padding.PSS.DIGEST_LENGTH),
    hashes.SHA256(),
)
```

The conceptual story we tell users is the brief's story — *"only the private-key holder can produce a signature; only the corresponding public key can verify it"* — which is true. The implementation is the modern, RFC 8017–compliant API.

**Code:** `app/crypto_core/signing.py::sign_payload`, `::verify_payload`.

### 4.2 Canonical payloads

Verification can only succeed if signer and verifier hash *exactly the same bytes*. We canonicalise via:

```python
json.dumps(payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")
```

**Code:** `signing.py::canonical_payload`. Tested in `tests/test_crypto_core.py::test_canonical_payload_is_deterministic`.

The signed payload always contains: purpose, request id/type/title/amount, requester id, decision, comment, signer id/username, signer cert serial, and signed timestamp. We store the **exact canonical string that was signed** in `signatures.signed_payload` alongside the base64 signature — this is what makes verification deterministic forever, and what makes tamper detection crisp.

### 4.3 What signing proves

| Property | How |
|---|---|
| **Integrity** | Verifier recomputes the digest of the stored canonical payload. Any mutation → different SHA-256 → PSS rejects. |
| **Authentication of origin** | Verifier checks PSS against the public key inside the signer's CA-issued cert. Only the holder of the matching private key could produce a valid signature. |
| **Non-repudiation** | Same math + the cert's `content_commitment` key-usage bit. The signer cannot deny later — they (or someone with their decrypted private key) produced the signature. |
| **Trust binding** | The verifier also checks the cert's current status (`certificate_trusted_now`) — revoked or expired certs are flagged. |

**Code:** `app/routes/requests.py::sign_decision` and `::_verify_signature`. End-to-end test: `tests/test_signing_flow.py::test_approval_signing_and_verification`.

---

## 5. Confidentiality

### 5.1 In transit (TLS demo mode)

**Code:** `app/crypto_core/tls_dev.py::ensure_tls_cert`, plus `wsgi.py` and `scripts/run-https.bat`.

When `APPROVETRUST_HTTPS=1`, `wsgi.py` generates a self-signed RSA-2048 server certificate (SAN `localhost`) into `backend/ca/tls/` if absent and starts Flask with `ssl_context=(cert_path, key_path)`. The session cookie is then set `Secure=True` so browsers refuse to send it over plain HTTP. The browser will warn about the self-signed cert — that is exactly the trust model on display.

### 5.2 At rest

- User private keys: scrypt KEK + BestAvailableEncryption (see §2.2).
- CA private key: BestAvailableEncryption with the `APPROVETRUST_CA_PASSWORD` env var.
- Session cookies: `HttpOnly + SameSite=Lax`, and `Secure` in HTTPS mode.

### a-note-on-the-trust-model

> ApproveTrust uses a **server-managed encrypted keystore** — analogous to a cloud KMS / HSM-vault model. The advantage is that grader-friendly demos and signature reproducibility "just work" without WebCrypto plumbing. The honest tradeoff:
>
> - Compromise of the server + the user's password reveals the user's private key.
> - A pure client-custody model (private key only in the browser, signing via WebCrypto's `SubtleCrypto.sign`) eliminates that risk but complicates UX and demoing.
>
> The signing code is therefore structured behind a single `sign_payload(private_key, payload)` entry point so a future client-side path can call the same canonical payload builder + the same PSS parameters and produce signatures verifiable by the existing server-side verifier. (See `signing.py::sign_payload` and `::verify_payload` — they are pure functions of the key material and the payload.)

---

## 6. Revocation (CRL + enforcement)

**Code:** `app/routes/admin.py::revoke_cert`, `::crl`, plus enforcement in `routes/auth.py::login` and `routes/requests.py::_verify_signature`.

- Revoking a cert flips its `status` to `revoked` and stamps `revoked_at` + `revocation_reason`. The CRL view (`/api/admin/crl`) is the live list of `revoked` rows. The UI surfaces it at **CA console → Revocation list**.
- **At authentication time**, `User.active_certificate()` only returns valid certs, and `Certificate.is_valid_now()` enforces `status == valid` AND `now ∈ [issued_at, expires_at]`. A revoked user therefore cannot complete `/api/auth/login` — verified in `tests/test_auth_and_revocation.py::test_revoked_cert_cannot_login`.
- **At signature-verification time**, `_verify_signature` separately returns `signature_math_ok` (does PSS still verify?) and `certificate_trusted_now` (is the signer's cert currently valid?). The UI shows red "trust broken" if math passes but trust fails — verified in `tests/test_signing_flow.py::test_verification_flags_revoked_signer`. This is the **correct** PKI semantic: a past signature does not retroactively become invalid, but its trust value is downgraded.

---

## 7. Audit logging

**Code:** `app/security.py::audit`, model in `models.py::AuditLog`, route `routes/admin.py::audit_log`.

Every security-relevant event lands in `audit_logs`:

- `user.register`, `login.success`, `login.failed` (with reason codes: `invalid_credentials`, `replayed_nonce`, `expired_nonce`, `no_valid_cert`, `keystore_unlock_failed`, `signature_verify_failed`),
- `request.create`, `request.sign`, `request.sign.failed`,
- `cert.revoke`,
- `tamper.demo`,
- `logout`.

The admin UI provides a filterable table at **CA console → Audit log**.

---

## 8. Integrity / non-repudiation tamper demo

Two ways to run it:

1. **In-app.** Sign in as `root` (admin), open any signed request, click **Run tamper test**. The UI shows the SHA-256 of the original vs. the tampered payload, and the verification outcome flips from True to False.
2. **CLI.** `python scripts/demo_tamper.py` does the same against the most recently signed approval and prints the proof to the terminal in colour.

Backend endpoint: `routes/admin.py::tamper_demo`. The mutation is in-memory only — nothing is persisted, so re-running shows the same outcome.

---

## 9. Test coverage of the crypto core

```
tests/test_crypto_core.py
  test_keygen_produces_rsa2048
  test_keystore_roundtrip                 # wrong password is rejected
  test_ca_issues_chainable_user_cert      # chain verifies against CA
  test_sign_verify_happy_path
  test_tampered_payload_fails_verification
  test_wrong_key_fails_verification
  test_csr_proof_of_possession_required
  test_canonical_payload_is_deterministic

tests/test_auth_and_revocation.py
  test_register_then_login_challenge_response
  test_nonce_single_use                   # replay rejected
  test_wrong_password_rejected
  test_revoked_cert_cannot_login          # revocation enforced at auth

tests/test_signing_flow.py
  test_approval_signing_and_verification  # incl. tamper demo endpoint
  test_verification_flags_revoked_signer  # math OK, trust broken
```

Run them with `scripts/test.bat` (or `pytest -q` in `backend/`).

---

## 10. Known limitations (in the spirit of honest disclosure)

- **Server-managed keystore.** See §5 — not a true client-custody model.
- **No CT log, no SCT extensions, no OCSP responder.** We use a plain CRL view; CRLs are sufficient for the brief.
- **CA passphrase from env var.** In production this would come from an HSM/KMS; on the demo it lives in `APPROVETRUST_CA_PASSWORD` (default value in `config.py` for first-boot convenience).
- **Self-signed TLS cert in HTTPS demo.** Expected — there is no public root store entry for this project. The browser warning *is* the demonstration of how trust anchors work.
