from functools import wraps
from flask import request, jsonify
from services.auth_service import AuthService
from utils.error_handlers import ErrorHandler
import logging

logger = logging.getLogger(__name__)

def jwt_required(f):
    """JWT authentication decorator"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        auth_header = request.headers.get('Authorization')

        if not auth_header or not auth_header.startswith('Bearer '):
            return ErrorHandler.handle_auth_error("Missing or invalid authorization header")

        token = auth_header.split(' ')[1]

        admin = AuthService.get_current_admin(token)
        if not admin:
            return ErrorHandler.handle_auth_error("Invalid or expired token")

        # Add admin to request context for use in route handlers
        request.admin = admin

        return f(*args, **kwargs)

    return decorated_function

def get_current_admin():
    """Get current admin from JWT token in request"""
    auth_header = request.headers.get('Authorization')

    if not auth_header or not auth_header.startswith('Bearer '):
        return None

    token = auth_header.split(' ')[1]
    return AuthService.get_current_admin(token)