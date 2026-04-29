import jwt
import os
from datetime import datetime, timedelta
from models.user import Admin
from werkzeug.security import generate_password_hash
import logging

logger = logging.getLogger(__name__)

class AuthService:
    """Authentication service with JWT tokens"""

    SECRET_KEY = os.getenv("SECRET_KEY")
    ALGORITHM = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES = 30

    @classmethod
    def authenticate_admin(cls, email, password):
        """Authenticate admin user"""
        try:
            admin = Admin.find_by_email(email)
            if admin and admin.check_password(password):
                return admin
            return None
        except Exception as e:
            logger.exception("Error authenticating admin")
            return None

    @classmethod
    def register_admin(cls, email, password, name):
        """Register new admin user"""
        try:
            # Check if admin already exists
            existing_admin = Admin.find_by_email(email)
            if existing_admin:
                return None, "Admin with this email already exists"

            # Create new admin
            admin = Admin()
            admin.email = email
            admin.name = name
            admin.set_password(password)
            admin.must_change_password = False
            admin.save()

            logger.info(f"New admin registered: {email}")
            return admin, None

        except Exception as e:
            logger.exception("Error registering admin")
            return None, "Unable to register admin at this time. Please try again later."

    @classmethod
    def create_access_token(cls, data: dict):
        """Create JWT access token"""
        to_encode = data.copy()
        expire = datetime.utcnow() + timedelta(minutes=cls.ACCESS_TOKEN_EXPIRE_MINUTES)
        to_encode.update({"exp": expire})
        encoded_jwt = jwt.encode(to_encode, cls.SECRET_KEY, algorithm=cls.ALGORITHM)
        return encoded_jwt

    @classmethod
    def verify_token(cls, token: str):
        """Verify JWT token"""
        try:
            payload = jwt.decode(token, cls.SECRET_KEY, algorithms=[cls.ALGORITHM])
            admin_id: str = payload.get("sub")
            if admin_id is None:
                return None
            return admin_id
        except jwt.PyJWTError:
            return None

    @classmethod
    def get_current_admin(cls, token: str):
        """Get current admin from token"""
        admin_id = cls.verify_token(token)
        if admin_id:
            try:
                return Admin.find_by_id(int(admin_id))
            except Exception as e:
                logger.exception("Error getting current admin")
                return None
        return None