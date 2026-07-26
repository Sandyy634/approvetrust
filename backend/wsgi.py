"""WSGI entry point. Used by `flask run` and the HTTPS demo runner."""
from app import create_app

app = create_app()


if __name__ == "__main__":
    import os

    if os.environ.get("APPROVETRUST_HTTPS") == "1":
        # HTTPS demo mode: self-signed server cert generated on demand.
        # This demonstrates confidentiality-in-transit (TLS) — see docs/CRYPTO.md.
        from app.crypto_core.tls_dev import ensure_tls_cert

        cert_path, key_path = ensure_tls_cert()
        app.run(
            host="127.0.0.1",
            port=5443,
            debug=False,
            ssl_context=(cert_path, key_path),
        )
    else:
        app.run(host="127.0.0.1", port=5000, debug=True)
