from flask import jsonify
import logging
from mysql.connector import Error as MySQLError
import razorpay.errors as razorpay_errors

logger = logging.getLogger(__name__)

class ErrorHandler:
    """Centralized error handling"""

    @staticmethod
    def handle_db_error(error, operation="database operation"):
        """Handle database errors"""
        error_str = str(error)
        logger.error(f"Database error during {operation}: {error_str}")

        if isinstance(error, MySQLError):
            error_code = error.errno

            if error_code == 2003:  # Can't connect to MySQL server
                return jsonify({
                    "error": "Database connection failed",
                    "message": "Unable to connect to the database. Please try again later.",
                    "type": "connection_error"
                }), 503

            elif error_code == 1062:  # Duplicate entry
                return jsonify({
                    "error": "Duplicate entry",
                    "message": "This record already exists in the database.",
                    "type": "duplicate_error"
                }), 409

            elif error_code == 1452:  # Foreign key constraint
                return jsonify({
                    "error": "Invalid reference",
                    "message": "The referenced record does not exist.",
                    "type": "constraint_error"
                }), 400

            else:
                return jsonify({
                    "error": "Database error",
                    "message": "A database error occurred. Please try again later.",
                    "type": "database_error"
                }), 500

        return jsonify({
            "error": "Database operation failed",
            "message": "An unexpected error occurred during database operation.",
            "type": "unknown_error"
        }), 500

    @staticmethod
    def handle_razorpay_error(error, operation="payment operation"):
        """Handle Razorpay errors"""
        error_str = str(error)
        logger.error(f"Razorpay error during {operation}: {error_str}")

        if isinstance(error, razorpay_errors.BadRequestError):
            return jsonify({
                "error": "Invalid payment data",
                "message": "The payment information could not be verified.",
                "success": False,
                "type": "payment_verification_error"
            }), 400

        elif isinstance(error, razorpay_errors.ServerError):
            return jsonify({
                "error": "Payment gateway error",
                "message": "The payment gateway is temporarily unavailable.",
                "success": False,
                "type": "gateway_error"
            }), 503

        else:
            return jsonify({
                "error": "Payment operation failed",
                "message": "An error occurred during payment processing.",
                "success": False,
                "type": "payment_error"
            }), 500

    @staticmethod
    def handle_validation_error(error):
        """Handle validation errors"""
        logger.warning(f"Validation error: {str(error)}")
        return jsonify({
            "error": "Validation failed",
            "message": str(error),
            "type": "validation_error"
        }), 400

    @staticmethod
    def handle_auth_error(message="Authentication required"):
        """Handle authentication errors"""
        logger.warning(f"Authentication error: {message}")
        return jsonify({
            "error": "Authentication failed",
            "message": message,
            "type": "auth_error"
        }), 401

    @staticmethod
    def handle_generic_error(error, operation="operation"):
        """Handle generic errors"""
        logger.error(f"Unexpected error during {operation}: {str(error)}")
        return jsonify({
            "error": "Operation failed",
            "message": "An unexpected error occurred.",
            "type": "unexpected_error"
        }), 500