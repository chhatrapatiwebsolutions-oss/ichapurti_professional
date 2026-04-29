from flask import Flask, send_from_directory, request, jsonify, session, redirect
from dotenv import load_dotenv
from utils.rate_limiter import limiter
import os
from datetime import datetime, timedelta
import logging
from logging.handlers import RotatingFileHandler
import sys

# Load environment variables
load_dotenv()

# Import configuration
from config import Config, ProductionConfig

# Import routes
from routes.auth import auth_bp
from routes.member import member_bp
from routes.donation import donation_bp
from routes.admin import admin_bp

# Import services
from services.auth_service import AuthService

# Import utilities
from utils.error_handlers import ErrorHandler

# Validate environment variables
def validate_environment():
    """Validate that all required environment variables are set"""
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

# Setup logging
def setup_logging():
    """Configure logging for the Flask application"""
    log_filename = os.path.join(os.path.dirname(__file__), 'app.log')

    logger = logging.getLogger('ichapurti_app')
    logger.setLevel(logging.DEBUG)

    # Detailed formatter
    detailed_formatter = logging.Formatter(
        '%(asctime)s - %(name)s - %(levelname)s - [%(funcName)s:%(lineno)d] - %(message)s',
        datefmt='%Y-%m-%d %H:%M:%S'
    )

    # File handler with rotation
    file_handler = RotatingFileHandler(
        log_filename,
        maxBytes=10485760,  # 10MB
        backupCount=5
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(detailed_formatter)
    logger.addHandler(file_handler)

    # Console handler
    console_handler = logging.StreamHandler(sys.stdout)
    console_handler.setLevel(logging.INFO)
    console_formatter = logging.Formatter('%(levelname)s - %(message)s')
    console_handler.setFormatter(console_formatter)
    logger.addHandler(console_handler)

    return logger

# Validate environment and setup logging
validate_environment()
logger = setup_logging()

# Create Flask app
app = Flask(__name__, static_folder='../frontend', static_url_path='')

# Load SECRET_KEY (used for JWT signing)
app.secret_key = os.getenv("SECRET_KEY")

# Initialize rate limiter
limiter.init_app(app)

# Load configuration
environment = os.getenv('ENV', 'development').lower()
if environment == 'production':
    config = ProductionConfig()
    logger.info("[SECURE] Production mode enabled")
else:
    config = Config()
    logger.info("[INFO] Development mode enabled")

# Apply config (remove session config since we're using JWT)
app.config.from_object(config)
app.config['RATELIMIT_HEADERS_ENABLED'] = True
app.config['SESSION_COOKIE_HTTPONLY'] = True
app.config['SESSION_COOKIE_SECURE'] = environment == 'production'
app.config['JSON_SORT_KEYS'] = False

# Register blueprints
app.register_blueprint(auth_bp)
app.register_blueprint(member_bp)
app.register_blueprint(donation_bp)
app.register_blueprint(admin_bp)

# Global error handlers
@app.errorhandler(404)
def handle_404(error):
    logger.warning(f"404 Not Found: {request.method} {request.path}")
    return jsonify({
        "error": "Not found",
        "message": "The requested resource was not found."
    }), 404

@app.errorhandler(500)
def handle_500(error):
    logger.exception("Unhandled internal server error")
    return jsonify({
        "error": "Internal server error",
        "message": "An unexpected error occurred. Please try again later."
    }), 500

# Security headers middleware
@app.before_request
def redirect_to_https():
    """Redirect HTTP to HTTPS in production"""
    env = os.getenv('ENV', 'development').lower()

    if env == 'production':
        if request.host.startswith('localhost') or request.host.startswith('127.0.0.1'):
            return None

        forwarded_proto = request.headers.get('X-Forwarded-Proto')
        is_https = forwarded_proto.lower() == 'https' if forwarded_proto else request.scheme == 'https'

        if not is_https:
            url = request.url.replace('http://', 'https://', 1)
            logger.info(f"Redirecting HTTP to HTTPS: {request.url} -> {url}")
            return redirect(url, code=301)

    return None

@app.after_request
def add_security_headers(response):
    """Add security headers"""
    env = os.getenv('ENV', 'development').lower()
    origin = request.headers.get('Origin')

    allowed_origins = app.config.get('ALLOWED_ORIGINS', [])

    if env == 'production':
        if origin and origin in allowed_origins:
            response.headers['Access-Control-Allow-Origin'] = origin
        response.headers['Access-Control-Allow-Credentials'] = 'true'
    else:
        if origin and ('localhost' in origin or '127.0.0.1' in origin):
            response.headers['Access-Control-Allow-Origin'] = origin
        response.headers['Access-Control-Allow-Credentials'] = 'true'

    response.headers['Access-Control-Allow-Methods'] = 'GET, POST, PUT, DELETE, OPTIONS'
    response.headers['Access-Control-Allow-Headers'] = 'Content-Type, Authorization, X-Requested-With'
    response.headers['Access-Control-Max-Age'] = '3600'
    response.headers['Vary'] = 'Origin'
    response.headers['X-XSS-Protection'] = '1; mode=block'

    if env == 'production':
        response.headers['X-Content-Type-Options'] = 'nosniff'
        response.headers['X-Frame-Options'] = 'DENY'
        response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains; preload'
        response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self' 'unsafe-inline'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'"
        response.headers['Referrer-Policy'] = 'strict-origin-when-cross-origin'

    return response

# Handle CORS preflight
@app.route('/', methods=['OPTIONS'])
@app.route('/<path:path>', methods=['OPTIONS'])
def handle_options(path=None):
    return '', 200

# Static file serving
@app.route('/')
def home():
    return send_from_directory(app.static_folder, 'home.html')

@app.route('/<path:path>')
def static_files(path):
    return send_from_directory(app.static_folder, path)

# Health check
@app.route('/health', methods=['GET'])
def health():
    return jsonify({"status": "ok", "timestamp": datetime.utcnow().isoformat()}), 200

# Legacy route for compatibility
@app.route("/members", methods=["GET", "POST"])
def members_legacy():
    """Legacy endpoint for compatibility - redirects to proper API"""
    if request.method == 'GET':
        return redirect("/api/members", code=301)
    elif request.method == 'POST':
        return redirect("/api/members", code=307)  # Preserve POST data

if __name__ == "__main__":
    env = os.getenv('ENV', 'development').lower()
    debug_mode = (env != 'production')

    logger.info("=" * 60)
    logger.info("Flask Application Starting")
    logger.info(f"Server: 0.0.0.0:5000")
    logger.info(f"Environment: {env}")
    logger.info(f"DEBUG Mode: {debug_mode}")
    logger.info("=" * 60)

    app.run(host="0.0.0.0", port=5000, debug=debug_mode)