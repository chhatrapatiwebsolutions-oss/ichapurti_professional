from db import DatabaseManager
import logging

logger = logging.getLogger(__name__)

class DatabaseConnection:
    """Database connection manager - wrapper around DatabaseManager"""

    @classmethod
    def get_pool(cls):
        """Get connection pool"""
        return DatabaseManager.get_pool()

    @classmethod
    def get_connection(cls):
        """Get a connection from the pool"""
        return DatabaseManager.get_connection()

    @staticmethod
    def close_connection(connection, cursor=None):
        """Safely close database connection and cursor"""
        DatabaseManager.close_connection(connection, cursor)

    @classmethod
    def get_connection_context(cls):
        """Context manager for database connections"""
        return DatabaseManager.get_connection_context()

# For backward compatibility
def get_connection():
    """Legacy function for backward compatibility"""
    return DatabaseManager.get_connection()