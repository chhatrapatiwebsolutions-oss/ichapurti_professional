from models.database import DatabaseConnection
import logging
from werkzeug.security import generate_password_hash, check_password_hash
from datetime import datetime

logger = logging.getLogger(__name__)

class Admin:
    """Admin user model"""

    def __init__(self, id=None, email=None, password_hash=None, name=None,
                 must_change_password=False, created_at=None, updated_at=None):
        self.id = id
        self.email = email
        self.password_hash = password_hash
        self.name = name
        self.must_change_password = must_change_password
        self.created_at = created_at
        self.updated_at = updated_at

    @classmethod
    def find_by_email(cls, email):
        """Find admin by email"""
        conn = None
        cursor = None
        try:
            conn = DatabaseConnection.get_connection()
            cursor = conn.cursor(dictionary=True)

            cursor.execute(
                "SELECT * FROM admins WHERE email = %s",
                (email,)
            )
            result = cursor.fetchone()

            if result:
                return cls(**result)
            return None

        except Exception as e:
            logger.error(f"Error finding admin by email: {e}")
            raise
        finally:
            DatabaseConnection.close_connection(conn, cursor)

    @classmethod
    def find_by_id(cls, admin_id):
        """Find admin by ID"""
        conn = None
        cursor = None
        try:
            conn = DatabaseConnection.get_connection()
            cursor = conn.cursor(dictionary=True)

            cursor.execute(
                "SELECT * FROM admins WHERE id = %s",
                (admin_id,)
            )
            result = cursor.fetchone()

            if result:
                return cls(**result)
            return None

        except Exception as e:
            logger.error(f"Error finding admin by ID: {e}")
            raise
        finally:
            DatabaseConnection.close_connection(conn, cursor)

    def check_password(self, password):
        """Check password against hash"""
        return check_password_hash(self.password_hash, password)

    def set_password(self, password):
        """Set new password hash"""
        self.password_hash = generate_password_hash(password)

    def save(self):
        """Save admin to database"""
        conn = None
        cursor = None
        try:
            conn = DatabaseConnection.get_connection()
            cursor = conn.cursor()

            if self.id:
                # Update existing
                cursor.execute(
                    "UPDATE admins SET email = %s, password_hash = %s, name = %s, must_change_password = %s WHERE id = %s",
                    (self.email, self.password_hash, self.name, self.must_change_password, self.id)
                )
            else:
                # Insert new
                cursor.execute(
                    "INSERT INTO admins (email, password_hash, name, must_change_password) VALUES (%s, %s, %s, %s)",
                    (self.email, self.password_hash, self.name, self.must_change_password)
                )
                self.id = cursor.lastrowid

            conn.commit()
            logger.info(f"Admin saved: {self.email}")

        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"Error saving admin: {e}")
            raise
        finally:
            DatabaseConnection.close_connection(conn, cursor)


class Member:
    """Member model"""

    def __init__(self, id=None, name=None, email=None, phone=None, address=None,
                 joined=None, created_at=None, updated_at=None):
        self.id = id
        self.name = name
        self.email = email
        self.phone = phone
        self.address = address
        self.joined = joined
        self.created_at = created_at
        self.updated_at = updated_at

    @classmethod
    def find_all(cls):
        """Find all members"""
        conn = None
        cursor = None
        try:
            conn = DatabaseConnection.get_connection()
            cursor = conn.cursor(dictionary=True)

            cursor.execute("SELECT * FROM members ORDER BY created_at DESC")
            results = cursor.fetchall()

            return [cls(**result) for result in results]

        except Exception as e:
            logger.error(f"Error finding all members: {e}")
            raise
        finally:
            DatabaseConnection.close_connection(conn, cursor)

    def save(self):
        """Save member to database"""
        conn = None
        cursor = None
        try:
            conn = DatabaseConnection.get_connection()
            cursor = conn.cursor()

            if self.id:
                # Update existing
                cursor.execute(
                    "UPDATE members SET name = %s, email = %s, phone = %s, address = %s WHERE id = %s",
                    (self.name, self.email, self.phone, self.address, self.id)
                )
            else:
                # Insert new
                self.joined = datetime.now().date()
                cursor.execute(
                    "INSERT INTO members (name, email, phone, address, joined) VALUES (%s, %s, %s, %s, %s)",
                    (self.name, self.email, self.phone, self.address, self.joined)
                )
                self.id = cursor.lastrowid

            conn.commit()
            logger.info(f"Member saved: {self.name}")

        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"Error saving member: {e}")
            raise
        finally:
            DatabaseConnection.close_connection(conn, cursor)