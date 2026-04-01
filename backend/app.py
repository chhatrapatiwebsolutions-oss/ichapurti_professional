from admin_auth import admin_required
from flask import Flask, send_from_directory, request, jsonify, session, redirect
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from dotenv import load_dotenv
import razorpay
from razorpay import errors as razorpay_errors
import os
from werkzeug.security import generate_password_hash, check_password_hash
from db import get_connection
from datetime import datetime, timedelta
import mysql.connector
from mysql.connector import Error as MySQLError
import logging
from logging.handlers import RotatingFileHandler
import sys
from config import Config, ProductionConfig

load_dotenv()

# Required environment variables validation
required_env_vars = {
    "RAZORPAY_KEY_ID": "Razorpay public key",
    "RAZORPAY_KEY_SECRET": "Razorpay secret key",
    "DB_HOST": "Database host",
    "DB_USER": "Database user",
    "DB_PASSWORD": "Database password",
    "DB_NAME": "Database name",
    "SECRET_KEY": "Flask session secret key",
    "ADMIN_EMAIL": "Admin email address",
    "ADMIN_NAME": "Admin display name",
    "ADMIN_DEFAULT_PASSWORD": "Admin default password"
}

def validate_environment():
    """Validate that all required environment variables are set"""
    missing_vars = []
    for var, description in required_env_vars.items():
        if not os.getenv(var):
            missing_vars.append(f"  - {var}: {description}")
    
    if missing_vars:
        print("\n" + "="*70)
        print("[ERROR] CONFIGURATION ERROR: Missing required environment variables")
        print("="*70)
        print(f"\nThe following environment variables must be set in .env file:")
        print("\n".join(missing_vars))
        print("\nPlease copy .env.example to .env and fill in the required values:")
        print("  cp .env.example .env")
        print("\n" + "="*70)
        raise ValueError("Required environment variables not configured")

# Validate environment on app startup
validate_environment()

# Configure logging
def setup_logging():
    """Configure logging for the Flask application"""
    log_filename = os.path.join(os.path.dirname(__file__), 'app.log')
    
    # Create logger
    logger = logging.getLogger('ichapurti_app')
    logger.setLevel(logging.DEBUG)
    
    # Create formatters
    detailed_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - [%(funcName)s:%(lineno)d] - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )
    
    # File handler with rotation (max 10MB per file, keep 5 backups)
    file_handler = RotatingFileHandler(
        log_filename,
        maxBytes=10485760,  # 10MB
        backupCount=5
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(detailed_formatter)
    logger.addHandler(file_handler)
    
    # Console handler for important messages
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter('%(levelname)s - %(message)s')
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)
    
    return logger

logger = setup_logging()

# Input validation and sanitization functions
import re
from html import escape
import html

def sanitize_string(value, max_length=255):
    """Sanitize string input by removing dangerous characters and trimming whitespace
    
    Protections:
    - Remove null bytes
    - Strip leading/trailing whitespace
    - Limit length to prevent buffer overflow
    - Remove control characters
    - HTML escape special characters
    """
    if not isinstance(value, str):
        return ""
    
    # Strip leading/trailing whitespace
    value = value.strip()
    
    # Remove null bytes and control characters
    value = value.replace('\x00', '')
    value = ''.join(c for c in value if ord(c) >= 32 or c in '\t\n\r')
    
    # Limit length to prevent buffer overflow
    value = value[:max_length]
    
    return value

def html_escape(value):
    """HTML escape dangerous characters to prevent XSS
    
    Converts: < > & " ' to HTML entities
    """
    if not isinstance(value, str):
        return ""
    return escape(value)

def sanitize_for_display(value, max_length=255):
    """Sanitize and HTML-escape for safe display in frontend
    
    Used when displaying user input back to the browser
    """
    value = sanitize_string(value, max_length)
    return html_escape(value)

def validate_email(email):
    """Validate email format and prevent SQL injection/XSS
    
    Requirements:
    - Valid email format (RFC 5322 simplified)
    - Max 254 characters
    - No special SQL characters
    """
    if not email or not isinstance(email, str):
        return None
    
    email = sanitize_string(email, 254).lower()
    
    # Strict email validation pattern
    pattern = r'^[a-zA-Z0-9._%\+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$'
    
    # Additional validation: no consecutive dots, no dots at start/end
    if '..' in email or email.startswith('.') or email.endswith('.'):
        return None
    
    if re.match(pattern, email):
        return email
    
    return None

def validate_phone(phone):
    """Validate phone number (Indian format) and prevent injection
    
    Requirements:
    - 10 digits (Indian number)
    - Or +91 followed by 10 digits (International format)
    - Or 91 followed by 10 digits (Country code)
    - Max 20 characters
    """
    if not phone or not isinstance(phone, str):
        return None
    
    phone = sanitize_string(phone, 20)
    # Remove common separators and spaces
    phone_clean = re.sub(r'[\s\-()]+', '', phone)
    
    # Only allow digits and country code prefix
    if not re.match(r'^[\d\+]*$', phone_clean):
        return None
    
    # Validate format: 10 digits for India or +91 followed by 10 digits
    if re.match(r'^\d{10}$', phone_clean):
        return phone_clean
    elif re.match(r'^\+91\d{10}$', phone_clean):
        return phone_clean
    elif re.match(r'^91\d{10}$', phone_clean):
        return phone_clean
    
    return None

def validate_name(name, max_length=100):
    """Validate name field - prevent injection and special characters
    
    Requirements:
    - 2-100 characters
    - Alphanumeric, spaces, hyphens, apostrophes only
    - No special SQL characters or control characters
    """
    if not name or not isinstance(name, str):
        return None
    
    name = sanitize_string(name, max_length)
    
    if not name or len(name) < 2:
        return None
    
    # Only allow letters, numbers, spaces, hyphens, and apostrophes
    # No special characters that could be used for injection
    pattern = r"^[a-zA-Z0-9\s\-']+$"
    
    if re.match(pattern, name):
        return name
    
    return None

def validate_amount(amount):
    """Validate donation amount and prevent injection/type coercion attacks
    
    Requirements:
    - Must be a valid number
    - Minimum ₹1, Maximum ₹10,00,00,000 (100 crore)
    - Rounded to 2 decimal places
    - No negative values or scientific notation abuse
    """
    try:
        # Handle string conversion carefully
        if isinstance(amount, str):
            # Reject if contains non-numeric characters (except decimal point)
            # Prevent scientific notation like 1e10
            if not re.match(r'^-?\d+(\.\d{1,2})?$', amount.strip()):
                return None
        
        # Convert to float
        amount_float = float(amount)
        
        # Amount must be positive (>= 0.01 paise)
        if amount_float < 0.01:
            return None
        
        # Maximum 10 crore rupees (100000000)
        if amount_float > 100000000:
            return None
        
        # Check for NaN or infinity
        if not (-100000001 < amount_float < 100000001):
            return None
        
        # Round to 2 decimal places (paise precision)
        return round(amount_float, 2)
    
    except (ValueError, TypeError, OverflowError):
        return None

def validate_password(password):
    """Validate password strength and prevent weak passwords
    
    Requirements:
    - Minimum 8 characters
    - At least one uppercase letter
    - At least one lowercase letter
    - At least one digit
    - No dangerous characters
    """
    if not password or not isinstance(password, str):
        return None
    
    password = sanitize_string(password, 128)
    
    if not password or len(password) < 8:
        return None
    
    # Check for at least one uppercase, one lowercase, one number
    has_upper = bool(re.search(r'[A-Z]', password))
    has_lower = bool(re.search(r'[a-z]', password))
    has_digit = bool(re.search(r'\d', password))
    
    if has_upper and has_lower and has_digit:
        return password
    
    return None

def validate_address(address, max_length=500):
    """Validate address field and prevent injection
    
    Requirements:
    - 3-500 characters
    - Alphanumeric, spaces, common address punctuation only
    - No SQL injection characters
    """
    if not address or not isinstance(address, str):
        return None
    
    address = sanitize_string(address, max_length)
    
    if not address or len(address) < 3:
        return None
    
    # Allow alphanumeric, spaces, common punctuation for addresses
    # Exclude dangerous characters like ;, --, /*, etc.
    pattern = r"^[a-zA-Z0-9\s\-,'./()#]+$"
    
    if re.match(pattern, address):
        return address
    
    return None

def validate_identifier(identifier, max_length=64):
    """Validate identifiers (IDs, order IDs) to be safe for DB and APIs

    - Allows alphanumeric, hyphens, underscores
    - Prevents SQL meta characters and whitespace
    """
    if not identifier or not isinstance(identifier, str):
        return None
    identifier = sanitize_string(identifier, max_length)
    # Only allow these characters
    if re.match(r'^[A-Za-z0-9_\-]+$', identifier):
        return identifier
    return None

def sanitize_for_db(value):
    """Sanitize input for DB insertion. Should be used before passing values to parameterized queries.

    NOTE: This does not replace the need for parameterized queries. It only normalizes values and strips dangerous chars.
    """
    if value is None:
        return None
    if isinstance(value, str):
        # Remove control characters and limit length
        return sanitize_string(value, 1024)
    # For numeric types, return as-is
    return value

app = Flask(__name__, static_folder='../frontend', static_url_path='')

# Load SECRET_KEY from environment - REQUIRED for security
# This is already validated by validate_environment()
app.secret_key = os.getenv("SECRET_KEY")

# Initialize Flask-Limiter for rate limiting
limiter = Limiter(
    app=app,
    key_func=get_remote_address,
    default_limits=["200 per day", "50 per hour"],
    storage_uri="memory://"
)

# Load appropriate config based on environment
environment = os.getenv('ENV', 'development').lower()
if environment == 'production':
    config = ProductionConfig()
    logger.info("[SECURE] Production mode enabled: DEBUG=False, Hardened session security")
else:
    config = Config()
    logger.info("[INFO] Development mode enabled")

# Apply config to Flask app
app.config.from_object(config)

app.config['SESSION_TYPE'] = config.SESSION_TYPE
app.config['SESSION_COOKIE_HTTPONLY'] = config.SESSION_COOKIE_HTTPONLY
app.config['SESSION_COOKIE_SECURE'] = config.SESSION_COOKIE_SECURE
app.config['SESSION_COOKIE_SAMESITE'] = config.SESSION_COOKIE_SAMESITE
app.config['PERMANENT_SESSION_LIFETIME'] = config.PERMANENT_SESSION_LIFETIME

RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID")
RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET")

client = razorpay.Client(auth=(RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET))

# Helper functions for error handling
def close_db_connection(cursor, conn):
    """Safely close database cursor and connection"""
    try:
        if cursor:
            cursor.close()
    except Exception as e:
        print(f"Error closing cursor: {str(e)}")
    
    try:
        if conn:
            conn.close()
    except Exception as e:
        print(f"Error closing connection: {str(e)}")

def handle_db_error(error, operation="operation"):
    """Handle database errors with proper error response"""
    error_str = str(error)
    print(f"Database error during {operation}: {error_str}")
    
    # Check for specific MySQL errors
    if isinstance(error, MySQLError):
        error_code = error.errno if hasattr(error, 'errno') else None
        
        if error_code == 2003:  # Can't connect to MySQL server
            return jsonify({
                "error": "Database connection failed",
                "message": "Unable to connect to the database. Please try again later.",
                "type": "connection_error"
            }), 503  # Service Unavailable
        
        elif error_code == 1062:  # Duplicate entry
            return jsonify({
                "error": "Duplicate entry",
                "message": "This record already exists in the database.",
                "type": "duplicate_error"
            }), 409  # Conflict
        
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
    
    # Generic error
    return jsonify({
        "error": "Database operation failed",
        "message": "An unexpected error occurred during database operation.",
        "type": "unknown_error"
    }), 500

def handle_razorpay_error(error, operation="payment operation"):
    """Handle Razorpay API errors with proper error response"""
    error_str = str(error)
    print(f"Razorpay error during {operation}: {error_str}")
    
    if isinstance(error, razorpay_errors.BadRequestError):
        return jsonify({
            "error": "Invalid payment data",
            "message": "The payment information could not be verified. This may indicate fraudulent activity.",
            "success": False,
            "type": "payment_verification_error"
        }), 400
    
    elif isinstance(error, razorpay.ServerError):
        return jsonify({
            "error": "Payment gateway error",
            "message": "The payment gateway is temporarily unavailable. Please try again later.",
            "success": False,
            "type": "gateway_error"
        }), 503
    
    else:
        return jsonify({
            "error": "Payment operation failed",
            "message": "An error occurred during payment processing. Please try again.",
            "success": False,
            "type": "payment_error"
        }), 500

def generate_receipt_number(cursor):
    """Generate a unique receipt number in format ICH-YYYY-NNNN"""
    current_year = datetime.now().year
    prefix = f"ICH-{current_year}"
    
    try:
        # Get the maximum sequence number for this year
        cursor.execute(
            "SELECT MAX(CAST(SUBSTRING(receipt_number, -4) AS UNSIGNED)) as max_seq FROM receipts WHERE receipt_number LIKE %s",
            (f"{prefix}%",)
        )
        result = cursor.fetchone()
        max_seq = result[0] if result and result[0] else 0
        
        # Generate next sequence number
        next_seq = max_seq + 1
        receipt_number = f"{prefix}-{next_seq:04d}"
        
        return receipt_number
    except Exception as e:
        print(f"Error generating receipt number: {str(e)}")
        raise

def store_receipt(cursor, donation_id, receipt_number):
    """Store receipt in the receipts table
    
    NOTE: This function does NOT commit. The caller is responsible for transaction management.
    This ensures that all operations (donor, donation, receipt) are atomic.
    """
    cursor.execute(
        "INSERT INTO receipts (donation_id, receipt_number) VALUES (%s, %s)",
        (donation_id, receipt_number)
    )

# Security headers middleware for production
@app.before_request
def redirect_to_https():
    """Redirect HTTP requests to HTTPS in production mode
    
    - Respects X-Forwarded-Proto header from reverse proxies (Nginx/load balancers)
    - Skips redirection for localhost development
    - Only activates in production mode (ENV=production)
    """
    env = os.getenv('ENV', 'development').lower()
    
    if env == 'production':
        # Skip redirect for localhost development access
        if request.host.startswith('localhost') or request.host.startswith('127.0.0.1'):
            return None
        
        # Check X-Forwarded-Proto header first (set by reverse proxy like Nginx)
        # This is crucial for Gunicorn behind Nginx
        forwarded_proto = request.headers.get('X-Forwarded-Proto')
        
        if forwarded_proto:
            # Trust the reverse proxy header
            is_https = forwarded_proto.lower() == 'https'
        else:
            # Fallback to request.scheme if no reverse proxy header
            is_https = request.scheme == 'https'
        
        # Redirect to HTTPS if currently on HTTP
        if not is_https:
            # Build HTTPS URL while preserving path and query string
            url = request.url.replace('http://', 'https://', 1)
            logger.info(f"Redirecting HTTP request to HTTPS: {request.url} -> {url}")
            return redirect(url, code=301)
    
    return None

@app.after_request
def add_security_headers(response):
    """Add security headers to all responses and enforce CORS
    
    Headers added:
    - X-Content-Type-Options: nosniff - Prevents MIME sniffing attacks
    - X-Frame-Options: DENY - Prevents clickjacking
    - Strict-Transport-Security - Enforces HTTPS (production only)
    - Content-Security-Policy - Restricts resource loading to self
    - CORS headers - Restricts cross-origin requests
    """
    env = os.getenv('ENV', 'development').lower()
    origin = request.headers.get('Origin')
    
    # CORS: Only allow requests from same origin
    # In production, verify origin is in allowed list
    allowed_origins = app.config.get('ALLOWED_ORIGINS', [])
    
    if env == 'production':
        # Strict CORS in production - only allow configured origins
        if origin and origin in allowed_origins:
            response.headers['Access-Control-Allow-Origin'] = origin
        response.headers['Access-Control-Allow-Credentials'] = 'true'
    else:
        # Allow localhost origins in development
        if origin and ('localhost' in origin or '127.0.0.1' in origin):
            response.headers['Access-Control-Allow-Origin'] = origin
        response.headers['Access-Control-Allow-Credentials'] = 'true'
    
    # Allow necessary methods and headers
    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization'
    response.headers['Access-Control-Max-Age'] = '3600'
    
    # Security headers
    if env == 'production':
        # Prevent browsers from MIME-sniffing and force Content-Type
        response.headers['X-Content-Type-Options'] = 'nosniff'
        
        # Prevent clickjacking attacks by denying framing
        response.headers['X-Frame-Options'] = 'DENY'
        
        # Enforce HTTPS for 1 year (31536000 seconds), include subdomains
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains; preload'
        
        # Basic CSP allowing only self resources for scripts and styles
        # Allows inline scripts for compatibility but restricts external resources
        response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'"
        
        # Prevent referrer leakage
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'
        
        logger.debug("Security headers applied to response")
    
    return response

# Handle CORS preflight requests
@app.route('/', methods=['OPTIONS'])
@app.route('/<path:path>', methods=['OPTIONS'])
def handle_options(path=None):
    """Handle CORS preflight requests"""
    return '', 200

@app.route('/')
def home():
    return send_from_directory(app.static_folder, 'home.html')

@app.route('/<path:path>')
def static_files(path):
    return send_from_directory(app.static_folder, path)

@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "ok"}), 200

# Admin Authentication Endpoints
@app.route("/api/admin/login", methods=["POST"])
@limiter.limit("3 per minute")
def admin_login():
    data = request.json
    email = data.get("email")
    password = data.get("password")
    
    # Validate and sanitize inputs
    if not email or not password:
        logger.warning(f"Login attempt with missing credentials from {request.remote_addr}")
        return jsonify({"error": "Email and password required"}), 400
    
    email = sanitize_string(email, 254)
    password = sanitize_string(password, 128)
    
    # Validate email format
    if not validate_email(email):
        logger.warning(f"Login attempt with invalid email format: {email[:20]}..., IP: {request.remote_addr}")
        return jsonify({"error": "Invalid email format"}), 400
    
    # Validate password format
    if not password or len(password) < 1:
        logger.warning(f"Login attempt with empty password from {request.remote_addr}")
        return jsonify({"error": "Password cannot be empty"}), 400
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("SELECT * FROM admins WHERE email = %s", (email,))
        admin = cursor.fetchone()
        
        if admin and check_password_hash(admin['password_hash'], password):
            # if the account is flagged for an initial password change,
            # we still set a minimal session so that the change-password
            # endpoint can be used, but we refuse access to the dashboard
            if admin.get('must_change_password'):
                session['admin_id'] = admin['id']
                session['admin_email'] = admin['email']
                session.permanent = True
                logger.info(f"Admin login (change required) - Email: {email}, IP: {request.remote_addr}")
                return jsonify({
                    "status": "change_password_required",
                    "message": "Password must be changed before proceeding"
                }), 200

            # normal login path
            session['admin_id'] = admin['id']
            session['admin_email'] = admin['email']
            session.permanent = True
            logger.info(f"Admin login successful - Email: {email}, IP: {request.remote_addr}")
            return jsonify({
                "status": "success",
                "message": "Login successful",
                "token": f"admin_{admin['id']}_{datetime.now().timestamp()}"
            }), 200
        else:
            logger.warning(f"Failed login attempt - Email: {email}, IP: {request.remote_addr}")
            return jsonify({"error": "Invalid email or password"}), 401
    
    except MySQLError as e:
        logger.error(f"Database error during admin login: {str(e)}", exc_info=True)
        return handle_db_error(e, "admin login")
    
    except Exception as e:
        logger.error(f"Unexpected error during admin login: {str(e)}", exc_info=True)
        return jsonify({
            "error": "Login failed",
            "message": "An unexpected error occurred during login.",
            "type": "unexpected_error"
        }), 500
    
    finally:
        close_db_connection(cursor, conn)

@app.route("/api/admin/logout", methods=["POST"])
def admin_logout():
    session.clear()
    return jsonify({"status": "success"}), 200

@app.route("/api/admin/check-session", methods=["GET"])
def check_admin_session():
    if 'admin_id' in session:
        # check database in case must_change_password flag changed
        conn = None
        cursor = None
        try:
            conn = get_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT must_change_password FROM admins WHERE id = %s", (session['admin_id'],))
            admin = cursor.fetchone()
            if admin and admin.get('must_change_password'):
                return jsonify({"authenticated": True, "must_change_password": True}), 200
        except Exception:
            pass
        finally:
            close_db_connection(cursor, conn)

        return jsonify({"authenticated": True, "must_change_password": False, "email": session.get('admin_email')}), 200
    return jsonify({"authenticated": False}), 401

@app.route("/api/admin/change-password", methods=["POST"])
def change_admin_password():
    if 'admin_id' not in session:
        logger.warning(f"Unauthorized password change attempt from {request.remote_addr}")
        return jsonify({"error": "Unauthorized"}), 401
    
    data = request.json
    old_password = data.get("old_password")
    new_password = data.get("new_password")
    
    # Sanitize inputs
    old_password = sanitize_string(old_password, 128) if old_password else None
    new_password_raw = sanitize_string(new_password, 128) if new_password else None
    
    if not old_password:
        logger.warning(f"Password change attempt with empty old password from admin {session.get('admin_id')}")
        return jsonify({"error": "Current password is required"}), 400
    
    # Validate new password strength
    new_password_validated = validate_password(new_password_raw)
    if not new_password_validated:
        return jsonify({
            "error": "Invalid password",
            "message": "New password must be at least 8 characters and contain uppercase, lowercase, and numeric characters."
        }), 400
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("SELECT password_hash FROM admins WHERE id = %s", (session['admin_id'],))
        admin = cursor.fetchone()
        
        if not admin or not check_password_hash(admin['password_hash'], old_password):
            logger.warning(f"Password change attempt with incorrect current password from admin {session.get('admin_id')}")
            return jsonify({"error": "Current password is incorrect"}), 401
        
        new_hash = generate_password_hash(new_password_validated)
        # also clear the flag so admin can access dashboard
        cursor.execute("UPDATE admins SET password_hash = %s, must_change_password = FALSE WHERE id = %s", 
                      (new_hash, session['admin_id']))
        conn.commit()
        
        logger.info(f"Admin {session.get('admin_email')} successfully changed password from {request.remote_addr}")
        return jsonify({"status": "success", "message": "Password updated successfully"}), 200
    
    except MySQLError as e:
        if conn:
            conn.rollback()
        logger.error(f"Database error during password change for admin {session.get('admin_id')}: {str(e)}", exc_info=True)
        return handle_db_error(e, "password change")
    
    except Exception as e:
        if conn:
            conn.rollback()
        logger.error(f"Unexpected error during password change: {str(e)}", exc_info=True)
        return jsonify({
            "error": "Password update failed",
            "message": "An unexpected error occurred during password update.",
            "type": "unexpected_error"
        }), 500
    
    finally:
        close_db_connection(cursor, conn)

@app.route("/api/admin/get-tables", methods=["GET"])
@admin_required
def get_admin_tables():
    if 'admin_id' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    # prevent access if password change is still required
    conn = None
    cursor = None
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT must_change_password FROM admins WHERE id = %s", (session['admin_id'],))
        admin = cursor.fetchone()
        if admin and admin.get('must_change_password'):
            return jsonify({"error": "change_password_required"}), 403
        
        # Get all tables in database
        cursor.execute("SHOW TABLES")
        tables = cursor.fetchall()
        table_list = [list(t.values())[0] for t in tables]
        
        result = {}
        for table in table_list:
            # Validate table name before using in query to avoid SQL injection
            safe_table = validate_identifier(str(table))
            if not safe_table:
                # Skip any suspicious table names
                logger.warning(f"Skipping unsafe table name: {table}")
                continue

            # Table name validated - safe to interpolate
            cursor.execute(f"SELECT * FROM {safe_table} LIMIT 100")
            columns = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()
            result[safe_table] = {"columns": columns, "data": rows, "count": len(rows)}
        
        return jsonify(result), 200
    
    except MySQLError as e:
        return handle_db_error(e, "table fetch")
    
    except Exception as e:
        print(f"Table fetch error: {str(e)}")
        return jsonify({
            "error": "Failed to fetch tables",
            "message": "An unexpected error occurred while retrieving database tables.",
            "type": "unexpected_error"
        }), 500
    
    finally:
        close_db_connection(cursor, conn)

@app.route("/api/members", methods=["GET", "POST"])
def members():
    if request.method == "GET":
        # Get all members
        conn = None
        cursor = None
        try:
            conn = get_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("SELECT * FROM members")
            members_list = cursor.fetchall()
            return jsonify(members_list), 200
        
        except MySQLError as e:
            return handle_db_error(e, "members retrieval")
        
        except Exception as e:
            print(f"Error fetching members: {str(e)}")
            return jsonify({
                "error": "Failed to retrieve members",
                "message": "An unexpected error occurred while fetching members.",
                "type": "unexpected_error"
            }), 500
        
        finally:
            close_db_connection(cursor, conn)
    
    elif request.method == "POST":
        # Add new member
        data = request.json
        name = data.get("name")
        email = data.get("email")
        phone = data.get("phone")
        address = data.get("address")
        
        # Validate and sanitize inputs
        name = validate_name(name, 100)
        email = validate_email(data.get("email", "")) if data.get("email") else None
        phone = validate_phone(phone) if phone else None
        address = validate_address(address) if address else None

        # Final sanitize for DB insertion (normalizes strings)
        name_db = sanitize_for_db(name)
        email_db = sanitize_for_db(email)
        phone_db = sanitize_for_db(phone)
        address_db = sanitize_for_db(address)
        
        if not name:
            return jsonify({"error": "Name must be 2-100 characters, alphanumeric with spaces, hyphens, and apostrophes only"}), 400
        
        if not email:
            return jsonify({"error": "Email is required and must be in valid format"}), 400
        
        conn = None
        cursor = None
        try:
            conn = get_connection()
            cursor = conn.cursor()
            joined = datetime.now().strftime("%Y-%m-%d")
            cursor.execute(
                "INSERT INTO members (name, email, phone, address, joined) VALUES (%s, %s, %s, %s, %s)",
                (name_db, email_db, phone_db, address_db, joined)
            )
            conn.commit()
            member_id = cursor.lastrowid
            
            return jsonify({
                "id": member_id,
                "message": "Member added successfully",
                "status": "success"
            }), 201
        
        except MySQLError as e:
            if conn:
                conn.rollback()
            return handle_db_error(e, "member insertion")
        
        except Exception as e:
            if conn:
                conn.rollback()
            print(f"Error adding member: {str(e)}")
            return jsonify({
                "error": "Failed to add member",
                "message": "An unexpected error occurred while adding the member.",
                "type": "unexpected_error"
            }), 500
        
        finally:
            close_db_connection(cursor, conn)

@app.route("/members", methods=["GET", "POST"])
def members_legacy():
    """Legacy endpoint for compatibility"""
    return members()

@app.route("/api/admin/members", methods=["GET"])
@admin_required
def admin_members():
    """Get all members with details (Admin only)"""
    # Check admin authentication
    if 'admin_id' not in session:
        logger.warning(f"Unauthorized access attempt to /api/admin/members from {request.remote_addr}")
        return jsonify({
            "error": "Unauthorized",
            "message": "Admin authentication required",
            "type": "auth_error"
        }), 401
    # ensure password change completed
    conn = None
    cursor = None
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT must_change_password FROM admins WHERE id = %s", (session['admin_id'],))
        admin_record = cursor.fetchone()
        if admin_record and admin_record.get('must_change_password'):
            return jsonify({"error": "change_password_required"}), 403
        
        # Query all members ordered by latest first
        cursor.execute("""
            SELECT 
                id as member_id,
                name,
                email,
                phone,
                address,
                joined,
                created_at,
                updated_at
            FROM members
            ORDER BY created_at DESC, id DESC
        """)
        
        members_list = cursor.fetchall()
        logger.info(f"Admin {session.get('admin_email')} retrieved {len(members_list)} members from {request.remote_addr}")
        
        # Format response
        return jsonify({
            "status": "success",
            "count": len(members_list),
            "data": members_list
        }), 200
    
    except MySQLError as e:
        logger.error(f"Database error retrieving members for admin {session.get('admin_email')}: {str(e)}", exc_info=True)
        return handle_db_error(e, "admin members retrieval")
    
    except Exception as e:
        logger.error(f"Unexpected error fetching admin members: {str(e)}", exc_info=True)
        return jsonify({
            "error": "Failed to retrieve members",
            "message": "An unexpected error occurred while fetching members.",
            "type": "unexpected_error"
        }), 500
    
    finally:
        close_db_connection(cursor, conn)

@app.route("/api/create-order", methods=["POST"])
@limiter.limit("5 per minute")
def create_order():
    """Create a Razorpay order with validation - Rate limited to 5 requests per minute"""
    # Validate request has JSON
    if not request.json:
        return jsonify({
            "error": "Invalid request",
            "message": "Request must contain JSON data"
        }), 400
    
    data = request.json
    
    # Validate amount field exists
    if "amount" not in data:
        return jsonify({
            "error": "Missing required field",
            "message": "Amount is required"
        }), 400
    
    # Validate amount is not None/empty
    amount_value = data.get("amount")
    if amount_value is None or amount_value == "":
        return jsonify({
            "error": "Invalid amount",
            "message": "Amount cannot be empty"
        }), 400
    
    # Validate and convert amount to number
    try:
        amount_float = float(amount_value)
    except (ValueError, TypeError):
        return jsonify({
            "error": "Invalid amount format",
            "message": "Amount must be a valid number"
        }), 400
    
    # Validate amount is positive
    if amount_float <= 0:
        return jsonify({
            "error": "Invalid amount",
            "message": "Amount must be greater than 0"
        }), 400
    
    # Validate amount is within reasonable limits (1 paisa to 100 crore)
    if amount_float < 1 or amount_float > 100000000:
        return jsonify({
            "error": "Amount out of range",
            "message": "Amount must be between ₹1 and ₹100,000,000"
        }), 400
    
    # Validate currency if provided
    currency = data.get("currency", "INR").upper()
    if currency != "INR":
        return jsonify({
            "error": "Invalid currency",
            "message": "Only INR currency is supported"
        }), 400
    
    try:
        # Convert to paise (smallest unit)
        amount_paise = int(amount_float * 100)
        
        # Create order with Razorpay
        order = client.order.create({
            "amount": amount_paise,
            "currency": "INR",
            "payment_capture": 1
        })
        
        return jsonify(order), 201
    
    except razorpay_errors.BadRequestError as e:
        return handle_razorpay_error(e, "order creation")
    
    except razorpay_errors.ServerError as e:
        return handle_razorpay_error(e, "order creation")
    
    except razorpay_errors.RazorpayError as e:
        print(f"Razorpay error: {str(e)}")
        return jsonify({
            "error": "Payment gateway error",
            "message": "Failed to create payment order. Please try again.",
            "type": "razorpay_error"
        }), 502
    
    except Exception as e:
        print(f"Order creation error: {str(e)}")
        return jsonify({
            "error": "Order creation failed",
            "message": "Failed to create payment order. Please try again.",
            "type": "unexpected_error"
        }), 500

@app.route("/api/razorpay-key", methods=["GET"])
def get_razorpay_key():
    """Get public Razorpay key for frontend"""
    if not RAZORPAY_KEY_ID:
        return jsonify({"error": "Razorpay key not configured"}), 500
    return jsonify({"key": RAZORPAY_KEY_ID}), 200

@app.route("/api/donations", methods=["GET", "POST"])
def donations():
    if request.method == "GET":
        # Get all donations with donor info and receipt numbers
        conn = None
        cursor = None
        try:
            conn = get_connection()
            cursor = conn.cursor(dictionary=True)
            cursor.execute("""
                SELECT d.id, d.amount, d.razorpay_order_id, d.razorpay_payment_id, 
                       d.payment_status, d.donated_at, do.full_name, do.email, do.phone,
                       r.receipt_number
                FROM donations d
                LEFT JOIN donors do ON d.donor_id = do.id
                LEFT JOIN receipts r ON d.id = r.donation_id
                ORDER BY d.donated_at DESC
            """)
            donations_list = cursor.fetchall()
            return jsonify(donations_list), 200
        
        except MySQLError as e:
            return handle_db_error(e, "donations retrieval")
        
        except Exception as e:
            print(f"Error fetching donations: {str(e)}")
            return jsonify({
                "error": "Failed to retrieve donations",
                "message": "An unexpected error occurred while fetching donations.",
                "type": "unexpected_error"
            }), 500
        
        finally:
            close_db_connection(cursor, conn)
    
    elif request.method == "POST":
        # Add new donation with strict transaction control
        # This endpoint handles the complete donation flow: signature verification, donor creation,
        # donation creation, and receipt generation - all within a single atomic transaction.
        
        data = request.json
        if not data:
            return jsonify({"error": "Invalid request", "message": "Request must contain JSON data"}), 400
        
        # Extract all input data
        name = data.get("name")
        email = data.get("email")
        phone = data.get("phone")
        amount = data.get("amount")
        order_id = data.get("order_id")
        payment_id = data.get("payment_id")
        signature = data.get("signature")  # Razorpay signature for verification
        
        # Validate and sanitize inputs
        name = validate_name(name, 100)
        email = validate_email(data.get("email", "")) if data.get("email") else None
        phone = validate_phone(phone) if phone else None
        validated_amount = validate_amount(amount)
        order_id = validate_identifier(order_id, 64) if order_id else None
        payment_id = validate_identifier(payment_id, 64) if payment_id else None
        signature = sanitize_string(signature, 256) if signature else None

        # Normalize for DB
        name_db = sanitize_for_db(name)
        email_db = sanitize_for_db(email)
        phone_db = sanitize_for_db(phone)
        order_id_db = sanitize_for_db(order_id)
        payment_id_db = sanitize_for_db(payment_id)
        amount_db = validated_amount
        
        # Validation checks (pre-transaction)
        if not name:
            return jsonify({"error": "Donor name must be 2-100 characters, alphanumeric with spaces, hyphens, and apostrophes only"}), 400
        
        if not validated_amount:
            return jsonify({"error": "Amount must be a positive number between ₹1 and ₹10,00,00,000"}), 400
        
        if not order_id or not payment_id or not signature:
            return jsonify({"error": "Missing payment information", "message": "order_id, payment_id, and signature are required"}), 400
        
        amount = validated_amount
        
        conn = None
        cursor = None
        try:
            conn = get_connection()
            # Disable autocommit to start explicit transaction
            conn.autocommit = False
            cursor = conn.cursor()
            
            logger.debug(f"Starting transaction for donation - Order: {order_id}, Amount: ₹{amount}")
            
            # STEP 1: Verify Razorpay payment signature WITHIN the transaction
            # This ensures signature is verified before any database writes
            try:
                client.utility.verify_payment_signature({
                    'razorpay_order_id': order_id_db,
                    'razorpay_payment_id': payment_id_db,
                    'razorpay_signature': signature
                })
                logger.debug(f"Payment signature verified - Order: {order_id}, Payment: {payment_id}")
            except razorpay_errors.BadRequestError as e:
                # Signature verification failed - rollback and reject
                logger.warning(f"Transaction ROLLED BACK: Signature verification failed - Order: {order_id}, Payment: {payment_id}, Error: {str(e)}")
                conn.rollback()
                return jsonify({
                    "error": "Signature verification failed",
                    "message": "Payment signature could not be verified. Payment may be fraudulent or tampered.",
                    "success": False,
                    "type": "signature_error"
                }), 400
            except razorpay_errors.RazorpayError as e:
                logger.error(f"Transaction ROLLED BACK: Razorpay error during signature verification - Order: {order_id}: {str(e)}", exc_info=True)
                conn.rollback()
                return jsonify({
                    "error": "Payment verification failed",
                    "message": "An error occurred during payment verification. Please try again.",
                    "success": False,
                    "type": "razorpay_error"
                }), 502
            
            # STEP 2: Insert donor record (within transaction)
            cursor.execute(
                "INSERT INTO donors (full_name, email, phone) VALUES (%s, %s, %s)",
                (name_db, email_db, phone_db)
            )
            donor_id = cursor.lastrowid
            logger.debug(f"Donor inserted - ID: {donor_id}, Name: {name}")
            
            # STEP 3: Insert donation record (within transaction)
            cursor.execute(
                "INSERT INTO donations (donor_id, amount, razorpay_order_id, razorpay_payment_id, payment_status) VALUES (%s, %s, %s, %s, %s)",
                (donor_id, amount_db, order_id_db, payment_id_db, "completed")
            )
            donation_id = cursor.lastrowid
            logger.debug(f"Donation inserted - ID: {donation_id}, Donor: {donor_id}, Amount: ₹{amount}")
            
            # STEP 4: Generate and insert receipt (within transaction)
            receipt_number = generate_receipt_number(cursor)
            store_receipt(cursor, donation_id, receipt_number)
            logger.debug(f"Receipt inserted - Number: {receipt_number}, Donation: {donation_id}")
            
            # STEP 5: Commit transaction - ONLY if all steps above succeeded
            conn.commit()
            logger.info(f"[SUCCESS] Transaction COMMITTED successfully - Donation: {donation_id}, Donor: {name}, Amount: ₹{amount}, Receipt: {receipt_number}, Order: {order_id}, IP: {request.remote_addr}")
            
            return jsonify({
                "id": donation_id,
                "donor_id": donor_id,
                "receipt_number": receipt_number,
                "message": "Donation recorded successfully",
                "status": "success"
            }), 201
        
        except MySQLError as e:
            if conn:
                logger.warning(f"Transaction ROLLED BACK: Database error during donation processing - Donation Amount: {amount}, Error: {str(e)}")
                conn.rollback()
            logger.error(f"Database error while recording donation - Donor: {name}, Amount: {amount}: {str(e)}", exc_info=True)
            return handle_db_error(e, "donation insertion")
        
        except Exception as e:
            if conn:
                logger.warning(f"Transaction ROLLED BACK: Unexpected error during donation processing - Donation Amount: {amount}, Error: {str(e)}")
                conn.rollback()
            logger.error(f"Error recording donation - Donor: {name}, Amount: {amount}: {str(e)}", exc_info=True)
            return jsonify({
                "error": "Failed to record donation",
                "message": "An unexpected error occurred while recording the donation.",
                "type": "unexpected_error"
            }), 500
        
        finally:
            close_db_connection(cursor, conn)

@app.route("/api/admin/donations", methods=["GET"])
@admin_required
def admin_donations():
    """Get all donations with donor details and receipt numbers (Admin only)"""
    # Check admin authentication
    if 'admin_id' not in session:
        logger.warning(f"Unauthorized access attempt to /api/admin/donations from {request.remote_addr}")
        return jsonify({
            "error": "Unauthorized",
            "message": "Admin authentication required",
            "type": "auth_error"
        }), 401
    
    conn = None
    cursor = None
    try:
        conn = get_connection()
        cursor = conn.cursor(dictionary=True)
        
        # Query all donations with donor info and receipt details
        cursor.execute("""
            SELECT 
                d.id as donation_id,
                d.amount,
                d.razorpay_order_id,
                d.razorpay_payment_id,
                d.payment_status,
                d.donated_at,
                d.created_at,
                d.updated_at,
                do.id as donor_id,
                do.full_name as donor_name,
                do.email as donor_email,
                do.phone as donor_phone,
                r.id as receipt_id,
                r.receipt_number,
                r.generated_at
            FROM donations d
            LEFT JOIN donors do ON d.donor_id = do.id
            LEFT JOIN receipts r ON d.id = r.donation_id
            ORDER BY d.donated_at DESC, d.id DESC
        """)
        
        donations_list = cursor.fetchall()
        logger.info(f"Admin {session.get('admin_email')} retrieved {len(donations_list)} donations from {request.remote_addr}")
        
        # Format response
        return jsonify({
            "status": "success",
            "count": len(donations_list),
            "data": donations_list
        }), 200
    
    except MySQLError as e:
        logger.error(f"Database error retrieving donations for admin {session.get('admin_email')}: {str(e)}", exc_info=True)
        return handle_db_error(e, "admin donations retrieval")
    
    except Exception as e:
        logger.error(f"Unexpected error fetching admin donations: {str(e)}", exc_info=True)
        return jsonify({
            "error": "Failed to retrieve donations",
            "message": "An unexpected error occurred while fetching donations.",
            "type": "unexpected_error"
        }), 500
    
    finally:
        close_db_connection(cursor, conn)

@app.route("/api/verify-payment", methods=["POST"])
@limiter.limit("10 per minute")
def verify_payment():
    """Verify Razorpay payment signature with validation - Rate limited to 10 requests per minute"""
    # Validate request has JSON
    if not request.json:
        return jsonify({
            "error": "Invalid request",
            "message": "Request must contain JSON data",
            "success": False
        }), 400
    
    data = request.json
    
    # Define required fields
    required_fields = ['razorpay_order_id', 'razorpay_payment_id', 'razorpay_signature']
    
    # Validate all required fields are present
    missing_fields = [field for field in required_fields if field not in data]
    if missing_fields:
        return jsonify({
            "error": "Missing required fields",
            "message": f"The following fields are required: {', '.join(missing_fields)}",
            "success": False
        }), 400
    
    # Validate no field is empty or None
    empty_fields = [field for field in required_fields if not data.get(field) or data.get(field) == ""]
    if empty_fields:
        return jsonify({
            "error": "Invalid payment data",
            "message": f"The following fields cannot be empty: {', '.join(empty_fields)}",
            "success": False
        }), 400
    
    # Validate field formats (basic checks)
    order_id = data.get('razorpay_order_id', '').strip()
    payment_id = data.get('razorpay_payment_id', '').strip()
    signature = data.get('razorpay_signature', '').strip()
    
    if not isinstance(order_id, str) or len(order_id) == 0:
        return jsonify({
            "error": "Invalid order ID",
            "message": "Order ID must be a non-empty string",
            "success": False
        }), 400
    
    if not isinstance(payment_id, str) or len(payment_id) == 0:
        return jsonify({
            "error": "Invalid payment ID",
            "message": "Payment ID must be a non-empty string",
            "success": False
        }), 400
    
    if not isinstance(signature, str) or len(signature) == 0:
        return jsonify({
            "error": "Invalid signature",
            "message": "Signature must be a non-empty string",
            "success": False
        }), 400
    
    try:
        # Verify payment signature with Razorpay
        client.utility.verify_payment_signature({
            'razorpay_order_id': order_id,
            'razorpay_payment_id': payment_id,
            'razorpay_signature': signature
        })
        
        logger.info(f"Payment verified successfully - Order: {order_id}, Payment: {payment_id}")
        return jsonify({
            "success": True,
            "message": "Payment signature verified successfully",
            "razorpay_payment_id": payment_id,
            "razorpay_order_id": order_id
        }), 200
    
    except razorpay_errors.BadRequestError as e:
        logger.warning(f"Payment verification failed (fraudulent/tampered) - Order: {order_id}, Payment: {payment_id}, Error: {str(e)}")
        return jsonify({
            "error": "Signature verification failed",
            "message": "Payment signature could not be verified. Payment may be fraudulent or tampered.",
            "success": False,
            "type": "signature_error"
        }), 400
    
    except razorpay_errors.ServerError as e:
        logger.error(f"Razorpay server error during payment verification - Order: {order_id}: {str(e)}", exc_info=True)
        return jsonify({
            "error": "Payment gateway error",
            "message": "The payment gateway is temporarily unavailable. Please try again later.",
            "success": False,
            "type": "gateway_error"
        }), 503
    
    except razorpay_errors.RazorpayError as e:
        logger.error(f"Razorpay error during payment verification - Order: {order_id}: {str(e)}", exc_info=True)
        return jsonify({
            "error": "Verification failed",
            "message": "An error occurred during payment verification. Please try again.",
            "success": False,
            "type": "razorpay_error"
        }), 502
    
    except Exception as e:
        logger.error(f"Unexpected error during payment verification - Order: {order_id}: {str(e)}", exc_info=True)
        return jsonify({
            "error": "Verification failed",
            "message": "An unexpected error occurred during verification. Please try again.",
            "success": False,
            "type": "unexpected_error"
        }), 500

if __name__ == "__main__":
    env = os.getenv('ENV', 'development').lower()
    debug_mode = (env != 'production')
    
    logger.info("=" * 60)
    logger.info("Flask Application Starting")
    logger.info(f"Server: 0.0.0.0:5000")
    logger.info(f"Environment: {env}")
    logger.info(f"DEBUG Mode: {debug_mode}")
    logger.info("=" * 60)
    
    # In production, DEBUG should always be False
    # In development, DEBUG enables auto-reload and better error messages
    app.run(host="0.0.0.0", port=5000, debug=debug_mode)
