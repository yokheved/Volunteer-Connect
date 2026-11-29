from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.queries.list_client_requests import ListClientRequests

clients_bp = Blueprint("clients", __name__, url_prefix="/api/clients")


@clients_bp.get("/me/requests")
@jwt_required()
def list_my_client_requests():
    return jsonify(
        ListClientRequests().execute(
            int(get_jwt_identity()),
            {
                "status": request.args.get("status"),
                "from": request.args.get("from"),
                "to": request.args.get("to"),
            },
        )
    ), 200
