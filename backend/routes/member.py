from flask import Blueprint, request, jsonify
from utils.rate_limiter import limiter
from models.user import Member
from utils.validators import InputValidator, ValidationError
from utils.error_handlers import ErrorHandler
from utils.jwt_middleware import jwt_required
import logging

logger = logging.getLogger(__name__)

member_bp = Blueprint('member', __name__)

@member_bp.route('/api/members', methods=['GET', 'POST'])
@limiter.limit('100 per hour')
def members():
    """Members endpoint"""
    if request.method == 'GET':
        # Require admin authentication for viewing members
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return ErrorHandler.handle_auth_error("Missing or invalid authorization header")

        token = auth_header.split(' ')[1]
        from services.auth_service import AuthService
        admin = AuthService.get_current_admin(token)
        if not admin:
            return ErrorHandler.handle_auth_error("Invalid or expired token")

        try:
            members = Member.find_all()
            sanitized_members = [
                {
                    "id": member.id,
                    "name": InputValidator.sanitize_for_display(member.name),
                    "email": InputValidator.sanitize_for_display(member.email),
                    "phone": InputValidator.sanitize_for_display(member.phone),
                    "address": InputValidator.sanitize_for_display(member.address),
                    "joined": member.joined,
                    "created_at": member.created_at.isoformat() if member.created_at else None
                }
                for member in members
            ]
            return jsonify({
                "status": "success",
                "count": len(sanitized_members),
                "data": sanitized_members
            }), 200
        except Exception as e:
            return ErrorHandler.handle_generic_error(e, "retrieving members")

    elif request.method == 'POST':
        try:
            data = request.get_json()
            if not data:
                return jsonify({"error": "Invalid request", "message": "JSON data required"}), 400

            name = InputValidator.validate_name(data.get('name'))
            email = InputValidator.validate_email(data.get('email'))
            phone = InputValidator.validate_phone(data.get('phone'))
            address = InputValidator.validate_address(data.get('address'))

            member = Member(name=name, email=email, phone=phone, address=address)
            member.save()

            return jsonify({
                "status": "success",
                "id": member.id,
                "message": "Member added successfully"
            }), 201

        except ValidationError as e:
            return ErrorHandler.handle_validation_error(e)
        except Exception as e:
            logger.exception("Error adding member")
            return ErrorHandler.handle_generic_error(e, "adding member")

@member_bp.route('/api/admin/members', methods=['GET'])
def admin_members():
    """Admin members endpoint"""
    from flask import session
    from models.user import Admin
    from utils.error_handlers import ErrorHandler

    if 'admin_id' not in session:
        return ErrorHandler.handle_auth_error()

    try:
        admin = Admin.find_by_id(session['admin_id'])
        if not admin:
            return ErrorHandler.handle_auth_error("Admin not found")
    except Exception as e:
        return ErrorHandler.handle_auth_error()

    try:
        members = Member.find_all()
        return jsonify({
            "status": "success",
            "count": len(members),
            "data": members
        }), 200
    except Exception as e:
        return ErrorHandler.handle_generic_error(e, "retrieving admin members")