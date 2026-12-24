from flask import Blueprint, jsonify, request
from flask_jwt_extended import get_jwt_identity, jwt_required

from app.commands.create_matching_request import CreateMatchingRequest
from app.queries.get_matching_request import GetMatchingRequest

matching_bp = Blueprint("matching", __name__, url_prefix="/api/matching")


@matching_bp.route("", methods=["POST"], strict_slashes=False)
@jwt_required()
def create_matching_request():
    return jsonify(
        CreateMatchingRequest().execute(
            int(get_jwt_identity()),
            request.get_json(silent=True) or {},
        )
    ), 201


@matching_bp.get("/<int:matching_id>")
@jwt_required()
def get_matching_request(matching_id: int):
    return jsonify(GetMatchingRequest().execute(int(get_jwt_identity()), matching_id))
