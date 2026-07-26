"""Standalone tamper demo — proves integrity + non-repudiation visibly.

Picks the most recently signed approval, prints its canonical payload and
SHA-256, then mutates one field, re-hashes, and shows that the SAME PSS
signature now FAILS to verify. Restores nothing (the mutation is in-
memory only). Run with:

    python scripts/demo_tamper.py
"""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app import create_app  # noqa: E402
from app.crypto_core.signing import (  # noqa: E402
    canonical_payload,
    public_key_from_certificate,
    sha256_hex,
    verify_payload,
)
from app.models import Certificate, Signature  # noqa: E402


GREEN = "\033[92m"
RED = "\033[91m"
DIM = "\033[2m"
BOLD = "\033[1m"
END = "\033[0m"


def main() -> None:
    app = create_app()
    with app.app_context():
        sig = Signature.query.order_by(Signature.signed_at.desc()).first()
        if not sig:
            print("No signed requests in DB. Run `python backend/seed.py` first.")
            return

        cert = Certificate.query.filter_by(serial_number=sig.signer_cert_serial).first()
        assert cert

        original = json.loads(sig.signed_payload)
        original_canonical = canonical_payload(original).decode("utf-8")
        original_hash = sha256_hex(canonical_payload(original))

        cert_pub = public_key_from_certificate(bytes(cert.certificate_pem))
        original_ok = verify_payload(cert_pub, original_canonical, sig.signature_b64)

        print(f"{BOLD}=== ApproveTrust integrity tamper demo ==={END}\n")
        print(f"Request:  #{original['request_id']}  {original['request_title']!r}")
        print(f"Signer:   {original['signer_username']} (cert serial {cert.serial_number[:16]}…)")
        print(f"Decision: {original['decision']}\n")

        print(f"{DIM}-- ORIGINAL canonical payload --{END}")
        print(original_canonical[:200] + ("…" if len(original_canonical) > 200 else ""))
        print(f"SHA-256:  {original_hash}")
        print(f"Verify:   {GREEN}{original_ok}{END}\n")

        # Tamper: flip the decision to its opposite, or mangle the amount.
        tampered = dict(original)
        if tampered["decision"] == "approved":
            tampered["decision"] = "rejected"
        else:
            tampered["decision"] = "approved"
        if tampered.get("request_amount"):
            tampered["request_amount"] = float(tampered["request_amount"]) + 9999.0

        tampered_canonical = canonical_payload(tampered).decode("utf-8")
        tampered_hash = sha256_hex(canonical_payload(tampered))
        tampered_ok = verify_payload(cert_pub, tampered_canonical, sig.signature_b64)

        print(f"{DIM}-- TAMPERED canonical payload --{END}")
        print(tampered_canonical[:200] + ("…" if len(tampered_canonical) > 200 else ""))
        print(f"SHA-256:  {tampered_hash}")
        print(f"Verify:   {RED}{tampered_ok}{END}\n")

        print(f"{BOLD}Conclusion:{END}")
        print(
            "  Any single-bit change to the signed payload changes the SHA-256\n"
            "  digest. The PSS signature was produced over the ORIGINAL digest, so\n"
            "  verification of the tampered payload mathematically cannot succeed.\n"
            "  This demonstrates integrity (the data wasn't altered after signing)\n"
            "  AND non-repudiation (only the holder of the private key could have\n"
            "  produced a signature that verifies against the cert-bound public\n"
            "  key — the manager cannot later deny having signed)."
        )


if __name__ == "__main__":
    main()
