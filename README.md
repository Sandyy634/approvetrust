# ApproveTrust

**A secure digital approval system built on a real PKI.**  
Practical Cryptography coursework — Python + Flask backend, React + TypeScript + Tailwind frontend, SQLite, and the `cryptography` library for all primitives.

ApproveTrust replaces password-only workflow approvals (leave, expense, purchase, travel, overtime) with **X.509 certificates, challenge–response authentication, and RSA-PSS digital signatures**. Every approval decision is cryptographically signed by the manager, can be independently verified, and is tamper-evident.

---

## What's inside

| Property | How it's demonstrated |
|---|---|
| **Confidentiality** | HTTPS demo mode with a generated self-signed TLS server certificate. Private keys are encrypted at rest with `BestAvailableEncryption` using a scrypt-derived KEK. |
| **Integrity** | Every signed decision stores the *exact canonical JSON bytes* that were signed. Verification recomputes the SHA-256 digest; any change breaks the signature. There's a one-click tamper demo. |
| **Authentication** | Login is a true challenge–response: server issues a 32-byte single-use nonce, the user's private key signs it, the server verifies against the public key inside the user's CA-issued X.509 certificate. |
| **Non-repudiation** | Only the holder of the private key can produce a valid PSS signature over a payload. Each signed approval records the signer cert serial, the canonical payload, and the timestamp. |
| **Key management & revocation** | Self-signed Root CA on first boot. CA signs each user's CSR. Per-user encrypted keystore. Admin/CA console revokes certificates and surfaces a live CRL. Revoked users cannot authenticate; past signatures still verify mathematically but are flagged as "trust broken". |

---

## Architecture

```
┌──────────────────────────────┐         ┌──────────────────────────────┐
│  React + TS + Tailwind UI    │  /api   │   Flask + SQLAlchemy API     │
│  (Vite, lucide, React Query) │ ◄─────► │   - auth / requests / certs  │
└──────────────────────────────┘         │   - admin (CA) / audit       │
              ▲                          └──────────────────────────────┘
              │                                       │
              │ session cookie                        │
              │ (httponly + samesite)                 │
              ▼                                       ▼
        Browser TLS (HTTPS demo)              ┌──────────────────────┐
                                              │  SQLite              │
                                              │   users, certs,      │
                                              │   requests,          │
                                              │   signatures,        │
                                              │   audit_logs,        │
                                              │   auth_challenges    │
                                              └──────────────────────┘
                                                          ▲
                                                          │ uses
                                              ┌──────────────────────────┐
                                              │   crypto_core            │
                                              │   ├─ ca.py (Root CA)     │
                                              │   ├─ keys.py (scrypt+RSA)│
                                              │   ├─ signing.py (PSS)    │
                                              │   └─ tls_dev.py          │
                                              └──────────────────────────┘
                                                          ▲
                                                          │
                                              ┌──────────────────────┐
                                              │ ca/ on disk          │
                                              │  ca_key.pem (enc)    │
                                              │  ca_cert.pem         │
                                              │  tls/server_*.pem    │
                                              └──────────────────────┘
```

Full security mapping: see [`docs/CRYPTO.md`](docs/CRYPTO.md).

---

## Prerequisites

- **Python 3.11+** (developed/tested on 3.14)
- **Node.js 20+** (tested on 24)
- npm

> On Windows, use the **official Windows Python**, not MSYS2/MinGW Python — `cryptography` won't build wheels under MinGW.

---

## Setup (Windows)

```cmd
scripts\setup.bat
```

That:

1. creates a venv in `backend\.venv`,
2. installs `requirements.txt`,
3. installs npm packages,
4. seeds the demo CA, users, and sample requests.

## Setup (POSIX)

```bash
chmod +x scripts/*.sh
scripts/setup.sh
```

---

## Run — HTTP dev mode (default)

```cmd
scripts\run-dev.bat
```

(POSIX: `scripts/run-dev.sh`)

- Backend at <http://localhost:5000>
- Frontend at <http://localhost:5173> (Vite proxies `/api`)

## Run — HTTPS demo mode

```cmd
scripts\run-https.bat
```

(POSIX: `scripts/run-https.sh`)

The backend generates a self-signed TLS cert in `backend/ca/tls/` on first run and serves Flask over TLS on **<https://localhost:5443>**. The browser will show a "your connection is not private" warning — that is expected for a self-signed cert and is the whole point of the demo (we control the CA, not a public root store).

---

## Demo credentials (all use password `Demo@1234`)

| Username | Role | Purpose |
|---|---|---|
| `root` | admin | Admin console + tamper test |
| `ca`   | ca | Certificate Authority operator |
| `mira` | manager | Approves/rejects requests |
| `alex` | employee | Submits requests |
| `sara` | employee | Submits requests |

A few sample requests are seeded — some already approved and signed by `mira`.

---

## Running tests

```cmd
scripts\test.bat
```

or directly:

```bash
cd backend
pytest -q
```

The suite covers:

- RSA-2048 keygen.
- Keystore round-trip (correct password decrypts; wrong password rejected).
- CA-signed user cert chains to the Root CA.
- CSR proof-of-possession: CA refuses mismatched public key.
- Sign/verify happy path.
- **Tampered payload** fails verification.
- **Wrong key** fails verification.
- End-to-end register → challenge → login.
- Nonce single-use / replay rejection.
- Revoked certificate **cannot authenticate**.
- Revoked signer's past signature: signature math passes, **trust flagged broken**.
- Full `tamper-demo` endpoint.

---

## Tamper demo (CLI)

```cmd
backend\.venv\Scripts\python.exe scripts\demo_tamper.py
```

Prints the canonical signed payload of the most recent signed approval, its SHA-256, mutates one field (decision / amount), and shows the same signature now fails to verify. There's also an in-app **"Run tamper test"** button on any signed request when logged in as an admin.

---

## Notable design decisions

- **Server-managed encrypted keystore.** Each user's RSA private key is stored encrypted (PKCS#8 + `BestAvailableEncryption`) with a scrypt-derived key from the user's password. Decryption happens server-side at signing time, then the plaintext key never persists. The tradeoff vs. client-only key custody (and how to migrate to WebCrypto later) is discussed in [`docs/CRYPTO.md`](docs/CRYPTO.md#a-note-on-the-trust-model).
- **Real RSA-PSS, not "encrypt the hash".** The codebase implements signatures with `private_key.sign(..., padding.PSS(...), hashes.SHA256())`. The comments explain the conceptual model accurately, but the API used is the modern, correct one.
- **Canonical JSON payloads.** Every signed payload is serialized with sorted keys and minimal whitespace so the verifier produces the exact same bytes the signer hashed. This is what makes the tamper demo crisp.
- **No primitives rolled in-house.** Everything is `cryptography` (which delegates to OpenSSL).

---

## Project layout

```
.
├── backend/
│   ├── app/
│   │   ├── __init__.py          # Flask app factory + CA bootstrap
│   │   ├── extensions.py        # SQLAlchemy instance
│   │   ├── models.py            # ORM
│   │   ├── security.py          # session, login_required, audit
│   │   ├── crypto_core/
│   │   │   ├── ca.py            # Root CA + cert issuance
│   │   │   ├── keys.py          # RSA keygen + scrypt keystore
│   │   │   ├── signing.py       # PSS sign/verify + canonical JSON
│   │   │   └── tls_dev.py       # HTTPS-demo server cert
│   │   └── routes/              # auth, requests, certificates, admin, health
│   ├── tests/                   # pytest suite
│   ├── seed.py                  # idempotent demo seed
│   ├── wsgi.py                  # entry point (HTTP + HTTPS modes)
│   ├── config.py
│   └── requirements.txt
├── frontend/                    # Vite + React + TS + Tailwind
│   ├── src/
│   │   ├── App.tsx
│   │   ├── api.ts
│   │   ├── auth.tsx
│   │   ├── layout/AppShell.tsx
│   │   ├── components/{SignatureStatus,StatusBadge,Toast}.tsx
│   │   └── pages/{Login,Register,Dashboard,Requests,NewRequest,
│   │              RequestDetail,ApprovalQueue,MyCertificate,
│   │              Certificates,CRL,AuditLog}.tsx
│   ├── tailwind.config.js
│   └── vite.config.ts
├── scripts/                     # setup / run-dev / run-https / test / demo_tamper
└── docs/CRYPTO.md
```
