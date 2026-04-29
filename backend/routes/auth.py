from flask import Blueprint, request, jsonify
from utils.rate_limiter import limiter
from services.auth_service import AuthService
from models.user import Admin
from utils.validators import InputValidator, ValidationError
from utils.error_handlers import ErrorHandler
from utils.jwt_middleware import jwt_required, get_current_admin
from werkzeug.security import generate_password_hash
import logging

logger = logging.getLogger(__name__)

auth_bp = Blueprint('auth', __name__)

@auth_bp.route('/api/admin/register', methods=['POST'])
@limiter.limit('10 per minute')
def admin_register():
    """Admin registration endpoint"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "Invalid request", "message": "JSON data required"}), 400

        email = data.get('email')
        password = data.get('password')
        name = data.get('name')

        # Validate inputs
        email = InputValidator.validate_email(email)
        password = InputValidator.validate_password(password)
        name = InputValidator.validate_name(name)

        # Register admin
        admin, error = AuthService.register_admin(email, password, name)
        if error:
            return jsonify({"error": "Registration failed", "message": error}), 400

        # Create JWT token
        access_token = AuthService.create_access_token(data={"sub": str(admin.id)})

        logger.info(f"Admin registration successful: {email}")
        return jsonify({
            "status": "success",
            "message": "Registration successful",
            "token": access_token,
            "admin": {
                "id": admin.id,
                "email": InputValidator.sanitize_for_display(admin.email),
                "name": InputValidator.sanitize_for_display(admin.name)
            }
        }), 201

    except ValidationError as e:
        return ErrorHandler.handle_validation_error(e)
    except Exception as e:
        logger.exception("Admin registration error")
        return ErrorHandler.handle_generic_error(e, "admin registration")

@auth_bp.route('/api/admin/login', methods=['POST'])
@limiter.limit('10 per minute')
def admin_login():
    """Admin login endpoint"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "Invalid request", "message": "JSON data required"}), 400

        email = data.get('email')
        password = data.get('password')

        # Validate inputs
        email = InputValidator.validate_email(email)
        if not password or len(password.strip()) < 1:
            raise ValidationError("Password is required")

        password = InputValidator.sanitize_string(password, 128)

        # Authenticate
        admin = AuthService.authenticate_admin(email, password)
        if not admin:
            logger.warning(f"Failed login attempt for email: {email}")
            return jsonify({"error": "Invalid email or password"}), 401

        # Create JWT token
        access_token = AuthService.create_access_token(data={"sub": str(admin.id)})

        logger.info(f"Admin login successful: {email}")
        return jsonify({
            "status": "success",
            "message": "Login successful",
            "token": access_token,
            "admin": {
                "id": admin.id,
                "email": InputValidator.sanitize_for_display(admin.email),
                "name": InputValidator.sanitize_for_display(admin.name)
            }
        }), 200

    except ValidationError as e:
        return ErrorHandler.handle_validation_error(e)
    except Exception as e:
        logger.exception("Admin login error")
        return ErrorHandler.handle_generic_error(e, "admin login")

@auth_bp.route('/api/admin/logout', methods=['POST'])
@jwt_required
def admin_logout():
    """Admin logout endpoint"""
    # JWT logout is handled client-side by removing the token
    # Server-side, we just return success
    return jsonify({"status": "success", "message": "Logged out successfully"}), 200

@auth_bp.route('/api/admin/profile', methods=['GET'])
@jwt_required
def get_admin_profile():
    """Get current admin profile"""
    admin = request.admin
    return jsonify({
        "status": "success",
        "admin": {
            "id": admin.id,
            "email": InputValidator.sanitize_for_display(admin.email),
            "name": InputValidator.sanitize_for_display(admin.name),
            "created_at": admin.created_at.isoformat() if admin.created_at else None
        }
    }), 200

@auth_bp.route('/api/admin/change-password', methods=['POST'])
@jwt_required
@limiter.limit('20 per hour')
def change_admin_password():
    """Change admin password"""
    admin = request.admin

    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "Invalid request", "message": "JSON data required"}), 400

        old_password = data.get('old_password')
        new_password = data.get('new_password')

        # Validate inputs
        if not old_password:
            raise ValidationError("Current password is required")

        old_password = InputValidator.sanitize_string(old_password, 128)
        new_password = InputValidator.validate_password(new_password)

        # Verify old password
        if not admin.check_password(old_password):
            raise ValidationError("Current password is incorrect")

        # Update password
        admin.set_password(new_password)
        admin.save()

        logger.info(f"Admin password changed: {admin.email}")
        return jsonify({"status": "success", "message": "Password updated successfully"}), 200

    except ValidationError as e:
        return ErrorHandler.handle_validation_error(e)
    except Exception as e:
        return ErrorHandler.handle_generic_error(e, "password change")