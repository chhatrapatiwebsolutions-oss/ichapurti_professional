import mysql.connector
from mysql.connector import pooling, Error as MySQLError
import os
from dotenv import load_dotenv
import logging
from contextlib import contextmanager

# Load environment variables
load_dotenv()

# Setup logging
logger = logging.getLogger(__name__)

class DatabaseManager:
    """Database connection manager with connection pooling"""

    _pool = None
    _pool_config = {
        'pool_name': 'ichapurti_pool',
        'pool_size': 5,  # Adjust based on application needs
        'pool_reset_session': True,
        'autocommit': False,  # We'll manage transactions manually
        'connection_timeout': 30,
        'buffered': True
    }

    @classmethod
    def _get_pool_config(cls):
        """Get database connection configuration from environment"""
        required_vars = ['DB_HOST', 'DB_USER', 'DB_PASSWORD', 'DB_NAME']
        missing_vars = [var for var in required_vars if not os.getenv(var)]

        if missing_vars:
            error_msg = f"Missing required database environment variables: {', '.join(missing_vars)}"
            logger.error(error_msg)
            raise ValueError(error_msg)

        config = {
            'host': os.getenv('DB_HOST'),
            'user': os.getenv('DB_USER'),
            'password': os.getenv('DB_PASSWORD'),
            'database': os.getenv('DB_NAME'),
            **cls._pool_config
        }

        # Add port if specified
        db_port = os.getenv('DB_PORT')
        if db_port:
            config['port'] = int(db_port)

        return config

    @classmethod
    def get_pool(cls):
        """Get or create connection pool"""
        if cls._pool is None:
            try:
                config = cls._get_pool_config()
                cls._pool = mysql.connector.pooling.MySQLConnectionPool(**config)
                logger.info("Database connection pool created successfully")
            except MySQLError as e:
                logger.error(f"Failed to create database connection pool: {e}")
                raise RuntimeError(f"Database connection pool creation failed: {str(e)}")
            except Exception as e:
                logger.error(f"Unexpected error creating connection pool: {e}")
                raise RuntimeError(f"Unexpected error: {str(e)}")

        return cls._pool

    @classmethod
    def get_connection(cls):
        """Get a connection from the pool"""
        try:
            pool = cls.get_pool()
            conn = pool.get_connection()
            logger.debug("Database connection acquired from pool")
            return conn
        except MySQLError as e:
            error_msg = f"Failed to acquire database connection: {str(e)}"
            logger.error(error_msg)
            raise RuntimeError(error_msg)
        except Exception as e:
            error_msg = f"Unexpected error acquiring connection: {str(e)}"
            logger.error(error_msg)
            raise RuntimeError(error_msg)

    @classmethod
    def close_connection(cls, connection, cursor=None):
        """Safely close database connection and cursor"""
        if cursor:
            try:
                cursor.close()
                logger.debug("Database cursor closed")
            except Exception as e:
                logger.warning(f"Error closing cursor: {e}")

        if connection:
            try:
                connection.close()
                logger.debug("Database connection returned to pool")
            except Exception as e:
                logger.warning(f"Error closing connection: {e}")

    @classmethod
    def test_connection(cls):
        """Test database connectivity"""
        conn = None
        cursor = None
        try:
            conn = cls.get_connection()
            cursor = conn.cursor()
            cursor.execute("SELECT 1 as test")
            result = cursor.fetchone()
            if result and result[0] == 1:
                logger.info("Database connection test successful")
                return True
            else:
                logger.error("Database connection test failed - unexpected result")
                return False
        except MySQLError as e:
            logger.error(f"Database connection test failed: {e}")
            return False
        except Exception as e:
            logger.error(f"Unexpected error during connection test: {e}")
            return False
        finally:
            cls.close_connection(conn, cursor)

    @classmethod
    @contextmanager
    def get_connection_context(cls):
        """Context manager for database connections"""
        conn = None
        cursor = None
        try:
            conn = cls.get_connection()
            cursor = conn.cursor(dictionary=True)  # Return results as dictionaries
            yield conn, cursor
        except Exception as e:
            if conn:
                try:
                    conn.rollback()
                except Exception:
                    pass
            logger.error(f"Database operation failed: {e}")
            raise
        finally:
            cls.close_connection(conn, cursor)


# Legacy function for backward compatibility
def get_connection():
    """Legacy function - use DatabaseManager.get_connection() instead"""
    return DatabaseManager.get_connection()


# Health check function
def check_database_health():
    """Check if database is accessible and responding"""
    try:
        return DatabaseManager.test_connection()
    except Exception as e:
        logger.error(f"Database health check failed: {e}")
        return False


# Initialize pool on module import (lazy loading)
def init_pool():
    """Initialize the connection pool"""
    try:
        DatabaseManager.get_pool()
        logger.info("Database connection pool initialized")
    except Exception as e:
        logger.error(f"Failed to initialize database connection pool: {e}")
        raise
