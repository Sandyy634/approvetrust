"""ApproveTrust Flask application factory.

Wires:
  - SQLAlchemy ORM
  - Flask-CORS for the Vite dev server
  - Blueprints for auth, requests, certificates, admin, audit, health
  - CA bootstrap on first boot (generates Root CA key + self-signed cert)

Run modes are documented in the README; both HTTP-dev (default) and an
HTTPS-demo mode (self-signed server cert) are supported.
"""

from flask import Flask, jsonify
from flask_cors import CORS

from config import Config
from app.extensions import db
from app.crypto_core.ca import ensure_ca


def create_app(config_class: type = Config) -> Flask:
    app = Flask(__name__)
    app.config.from_object(config_class)

    CORS(
        app,
        supports_credentials=True,
        origins=["http://localhost:5173", "https://localhost:5173"],
    )

    db.init_app(app)

    # Register blueprints
    from app.routes.health import bp as health_bp
    from app.routes.auth import bp as auth_bp
    from app.routes.requests import bp as requests_bp
    from app.routes.certificates import bp as certs_bp
    from app.routes.admin import bp as admin_bp

    app.register_blueprint(health_bp, url_prefix="/api")
    app.register_blueprint(auth_bp, url_prefix="/api/auth")
    app.register_blueprint(requests_bp, url_prefix="/api/requests")
    app.register_blueprint(certs_bp, url_prefix="/api/certificates")
    app.register_blueprint(admin_bp, url_prefix="/api/admin")

    @app.errorhandler(404)
    def not_found(_e):
        return jsonify({"error": "not_found"}), 404

    # Bootstrap CA + DB on first boot
    with app.app_context():
        db.create_all()
        ensure_ca(app.config)

    return app
