"""Health endpoint — confirms the API and CA are up."""
from flask import Blueprint, jsonify, current_app
from pathlib import Path

bp = Blueprint("health", __name__)


@bp.route("/health", methods=["GET"])
def health():
    ca_cert = Path(current_app.config["CA_CERT_PATH"])
    return jsonify(
        {
            "status": "ok",
            "service": "ApproveTrust",
            "ca_ready": ca_cert.exists(),
        }
    )
