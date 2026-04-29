from flask import Blueprint, request, jsonify
from models.database import DatabaseConnection
from models.user import Admin
from utils.validators import InputValidator
from utils.error_handlers import ErrorHandler
from utils.jwt_middleware import jwt_required
import logging

logger = logging.getLogger(__name__)

admin_bp = Blueprint('admin', __name__)

@admin_bp.route('/api/admin/get-tables', methods=['GET'])
@jwt_required
def get_admin_tables():
    """Get all database tables for admin"""
    conn = None
    cursor = None
    try:
        conn = DatabaseConnection.get_connection()
        cursor = conn.cursor()

        # Get all tables
        cursor.execute("SHOW TABLES")
        tables_result = cursor.fetchall()
        table_names = [list(t.values())[0] for t in tables_result]

        result = {}
        for table in table_names:
            # Validate table name and ensure it is safe for SQL identifier usage
            safe_table = InputValidator.validate_identifier(str(table))
            if not safe_table:
                logger.warning(f"Skipping unsafe table name: {table}")
                continue

            safe_table = safe_table.replace('`', '')
            query = f"SELECT * FROM `{safe_table}` LIMIT 100"
            cursor.execute(query)
            columns = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()
            result[safe_table] = {
                "columns": columns,
                "data": rows,
                "count": len(rows)
            }

        return jsonify(result), 200

    except Exception as e:
        logger.exception("Error retrieving admin tables")
        return ErrorHandler.handle_generic_error(e, "retrieving tables")
    finally:
        DatabaseConnection.close_connection(conn, cursor)