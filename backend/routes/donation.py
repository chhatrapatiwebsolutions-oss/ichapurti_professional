from flask import Blueprint, request, jsonify
from utils.rate_limiter import limiter
from services.donation_service import DonationService
from utils.validators import InputValidator, ValidationError
from utils.error_handlers import ErrorHandler
from utils.jwt_middleware import jwt_required
import logging

logger = logging.getLogger(__name__)

donation_bp = Blueprint('donation', __name__)

# Initialize services
donation_service = DonationService()

@donation_bp.route('/api/create-order', methods=['POST'])
@limiter.limit('30 per hour')
def create_order():
    """Create Razorpay order with enhanced validation and rate limiting"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "Invalid request", "message": "JSON data required"}), 400

        amount = InputValidator.validate_amount(data.get('amount'))

        # Additional validation for live-ready
        if amount < 1:
            raise ValidationError("Minimum donation amount is ₹1")
        if amount > 100000:
            raise ValidationError("Maximum donation amount is ₹1,00,000")

        # Validate currency
        currency = data.get('currency', 'INR').upper()
        if currency != 'INR':
            raise ValidationError("Only INR currency is supported")

        # Optional donor info for order notes
        donor_info = {
            'name': data.get('name'),
            'email': data.get('email'),
            'phone': data.get('phone')
        }

        order = donation_service.create_order(amount, currency, donor_info)
        logger.info(f"Created Razorpay order {order['id']} for amount ₹{amount} {currency}")

        # Return only necessary fields for frontend
        return jsonify({
            "id": order["id"],
            "amount": order["amount"],
            "currency": order["currency"],
            "receipt": order.get("receipt"),
            "status": order["status"]
        }), 201

    except ValidationError as e:
        return ErrorHandler.handle_validation_error(e)
    except ValueError as e:
        logger.warning(f"Create order validation failed: {e}")
        return jsonify({"error": "Invalid payment data", "message": "Unable to create payment order with provided details."}), 400
    except Exception as e:
        logger.exception("Unexpected error creating Razorpay order")
        return ErrorHandler.handle_generic_error(e, "creating order")

@donation_bp.route('/api/razorpay-key', methods=['GET'])
def get_razorpay_key():
    """Get Razorpay public key"""
    from services.razorpay_service import RazorpayService
    try:
        service = RazorpayService()
        return jsonify({"key": service.key_id}), 200
    except Exception as e:
        return ErrorHandler.handle_generic_error(e, "getting Razorpay key")

@donation_bp.route('/api/donations', methods=['GET', 'POST'])
@limiter.limit('50 per hour')
def donations():
    """Donations endpoint with enhanced security"""
    if request.method == 'GET':
        # Require admin authentication for viewing donations
        auth_header = request.headers.get('Authorization')
        if not auth_header or not auth_header.startswith('Bearer '):
            return ErrorHandler.handle_auth_error("Missing or invalid authorization header")

        token = auth_header.split(' ')[1]
        from services.auth_service import AuthService
        admin = AuthService.get_current_admin(token)
        if not admin:
            return ErrorHandler.handle_auth_error("Invalid or expired token")

        try:
            donations = donation_service.get_all_donations()
            sanitized_donations = [
                {
                    "id": donation.get('id'),
                    "amount": donation.get('amount'),
                    "razorpay_order_id": InputValidator.sanitize_for_display(donation.get('razorpay_order_id')),
                    "razorpay_payment_id": InputValidator.sanitize_for_display(donation.get('razorpay_payment_id')),
                    "payment_status": InputValidator.sanitize_for_display(donation.get('payment_status')),
                    "donated_at": donation.get('donated_at'),
                    "full_name": InputValidator.sanitize_for_display(donation.get('full_name')),
                    "email": InputValidator.sanitize_for_display(donation.get('email')),
                    "phone": InputValidator.sanitize_for_display(donation.get('phone')),
                    "receipt_number": InputValidator.sanitize_for_display(donation.get('receipt_number'))
                }
                for donation in donations
            ]
            return jsonify({
                "status": "success",
                "count": len(sanitized_donations),
                "data": sanitized_donations
            }), 200
        except Exception as e:
            return ErrorHandler.handle_generic_error(e, "retrieving donations")

    elif request.method == 'POST':
        try:
            data = request.get_json()
            if not data:
                return jsonify({"error": "Invalid request", "message": "JSON data required"}), 400

            # Enhanced validation for all required fields
            required_fields = ['name', 'email', 'phone', 'amount', 'order_id', 'payment_id', 'signature']
            for field in required_fields:
                if field not in data or not data[field]:
                    raise ValidationError(f"{field} is required")

            # Validate all inputs
            name = InputValidator.validate_name(data.get('name'))
            email = InputValidator.validate_email(data.get('email'))
            phone = InputValidator.validate_phone(data.get('phone'))
            amount = InputValidator.validate_amount(data.get('amount'))
            order_id = InputValidator.validate_identifier(data.get('order_id'))
            payment_id = InputValidator.validate_identifier(data.get('payment_id'))
            signature = InputValidator.sanitize_string(data.get('signature'), 256)

            # Additional security checks
            if len(signature) < 64:  # SHA256 signature should be at least 64 chars
                raise ValidationError("Invalid payment signature format")

            # Check for duplicate processing (basic rate limiting)
            existing_donation = donation_service.get_donation_by_payment_id(payment_id)
            if existing_donation:
                return jsonify({
                    "error": "Payment already processed",
                    "message": "This payment has already been recorded",
                    "donation_id": existing_donation['id']
                }), 409

            # Process donation with enhanced verification
            result = donation_service.process_donation(
                name, email, phone, amount, order_id, payment_id, signature
            )
            logger.info(f"Donation recorded successfully: payment_id={payment_id}, order_id={order_id}, amount=₹{amount}")

            return jsonify({
                "status": "success",
                "message": "Donation recorded successfully",
                "data": {
                    "donation_id": result["donation_id"],
                    "donor_id": result["donor_id"],
                    "receipt_number": result["receipt_number"],
                    "amount": result["amount"],
                    "payment_id": result["payment_id"],
                    "order_id": result["order_id"]
                }
            }), 201

        except ValidationError as e:
            return ErrorHandler.handle_validation_error(e)
        except ValueError as e:
            logger.warning(f"Donation verification failed: {e}")
            return jsonify({
                "error": "Payment verification failed",
                "message": "Donation could not be processed with the provided payment details.",
                "success": False,
                "type": "verification_error"
            }), 400
        except Exception as e:
            logger.exception("Unexpected error in donation processing")
            return ErrorHandler.handle_generic_error(e, "recording donation")

@donation_bp.route('/api/admin/donations', methods=['GET'])
def admin_donations():
    """Admin donations endpoint"""
    auth_header = request.headers.get('Authorization')
    if not auth_header or not auth_header.startswith('Bearer '):
        return ErrorHandler.handle_auth_error("Missing or invalid authorization header")

    token = auth_header.split(' ')[1]
    from services.auth_service import AuthService
    admin = AuthService.get_current_admin(token)
    if not admin:
        return ErrorHandler.handle_auth_error("Invalid or expired token")

    try:
        donations = donation_service.get_all_donations()
        return jsonify({
            "status": "success",
            "count": len(donations),
            "data": donations
        }), 200
    except Exception as e:
        return ErrorHandler.handle_generic_error(e, "retrieving admin donations")

@donation_bp.route('/api/payment-status/<order_id>', methods=['GET'])
@limiter.limit('100 per hour')
def get_payment_status(order_id):
    """Get payment status for an order"""
    try:
        # Validate order ID format
        order_id = InputValidator.validate_identifier(order_id)
        if not order_id.startswith('order_'):
            raise ValidationError("Invalid order ID format")

        status = donation_service.get_payment_status(order_id)
        if not status:
            return jsonify({
                "error": "Order not found",
                "message": "Payment order not found"
            }), 404

        return jsonify({
            "status": "success",
            "data": {
                "order_id": InputValidator.sanitize_for_display(status.get('order_id')),
                "status": InputValidator.sanitize_for_display(status.get('status')),
                "payment_status": InputValidator.sanitize_for_display(status.get('payment_status')),
                "payment_id": InputValidator.sanitize_for_display(status.get('payment_id')),
                "amount": status.get('amount')
            }
        }), 200

    except ValidationError as e:
        return ErrorHandler.handle_validation_error(e)
    except Exception as e:
        logger.exception("Error getting payment status")
        return ErrorHandler.handle_generic_error(e, "getting payment status")

@donation_bp.route('/api/webhook/razorpay', methods=['POST'])
def razorpay_webhook():
    """Handle Razorpay webhooks for payment confirmations"""
    try:
        # Get raw payload and signature
        payload = request.get_data(as_text=True)
        signature = request.headers.get('X-Razorpay-Signature')

        if not signature:
            logger.warning("Webhook received without signature")
            return jsonify({"error": "Missing signature"}), 400

        # Verify webhook signature
        from services.razorpay_service import RazorpayService
        service = RazorpayService()

        if not service.verify_webhook_signature(payload, signature):
            logger.warning("Webhook signature verification failed")
            return jsonify({"error": "Invalid signature"}), 400

        # Parse webhook data
        data = request.get_json()
        event = data.get('event')
        payment_entity = data.get('payload', {}).get('payment', {})

        if event == 'payment.captured':
            # Payment was successfully captured
            payment_id = payment_entity.get('id')
            order_id = payment_entity.get('order_id')

            logger.info(f"Payment captured via webhook: {payment_id}, Order: {order_id}")

            # Could trigger additional processing here if needed
            # For now, just log the successful payment

        elif event == 'payment.failed':
            # Payment failed
            payment_id = payment_entity.get('id')
            order_id = payment_entity.get('order_id')
            error_code = payment_entity.get('error_code')
            error_description = payment_entity.get('error_description')

            logger.warning(f"Payment failed via webhook: {payment_id}, Order: {order_id}, Error: {error_code}")

            # Handle payment failure
            donation_service.handle_payment_failure(order_id, payment_id, error_code, error_description)

        # Always return 200 to acknowledge receipt
        return jsonify({"status": "ok"}), 200

    except Exception as e:
        logger.exception("Error processing webhook")
        # Still return 200 to prevent Razorpay from retrying
        return jsonify({"status": "error", "message": "Internal processing error"}), 200

@donation_bp.route('/api/donation/<donation_id>', methods=['GET'])
def get_donation_details(donation_id):
    """Get donation details by ID (public route for receipts)"""
    try:
        # Validate donation ID
        donation_id = InputValidator.validate_identifier(donation_id)

        # Get donation details (without sensitive payment info)
        conn = None
        cursor = None
        try:
            from models.database import DatabaseConnection
            conn = DatabaseConnection.get_connection()
            cursor = conn.cursor(dictionary=True)

            cursor.execute("""
                SELECT d.id, d.amount, d.donated_at, d.payment_status,
                       do.full_name, do.email, r.receipt_number
                FROM donations d
                LEFT JOIN donors do ON d.donor_id = do.id
                LEFT JOIN receipts r ON d.id = r.donation_id
                WHERE d.id = %s
            """, (donation_id,))

            result = cursor.fetchone()
            if not result:
                return jsonify({
                    "error": "Donation not found",
                    "message": "Donation record not found"
                }), 404

            return jsonify({
                "status": "success",
                "data": {
                    "id": result.get('id'),
                    "amount": result.get('amount'),
                    "payment_status": InputValidator.sanitize_for_display(result.get('payment_status')),
                    "full_name": InputValidator.sanitize_for_display(result.get('full_name')),
                    "email": InputValidator.sanitize_for_display(result.get('email')),
                    "phone": InputValidator.sanitize_for_display(result.get('phone')),
                    "receipt_number": InputValidator.sanitize_for_display(result.get('receipt_number'))
                }
            }), 200

        finally:
            if conn:
                DatabaseConnection.close_connection(conn, cursor)

    except ValidationError as e:
        return ErrorHandler.handle_validation_error(e)
    except Exception as e:
        logger.exception("Error getting donation details")
        return ErrorHandler.handle_generic_error(e, "getting donation details")

@donation_bp.route('/api/verify-payment', methods=['POST'])
@limiter.limit('50 per hour')
def verify_payment():
    """Verify Razorpay payment signature"""
    try:
        data = request.get_json()
        if not data:
            return jsonify({"error": "Invalid request", "message": "JSON data required"}), 400

        required_fields = ['razorpay_order_id', 'razorpay_payment_id', 'razorpay_signature']
        for field in required_fields:
            if field not in data or not data[field]:
                return jsonify({
                    "error": "Missing required field",
                    "message": f"{field} is required",
                    "success": False
                }), 400

        order_id = InputValidator.validate_identifier(data['razorpay_order_id'])
        payment_id = InputValidator.validate_identifier(data['razorpay_payment_id'])
        signature = InputValidator.sanitize_string(data['razorpay_signature'], 256)

        from services.razorpay_service import RazorpayService
        service = RazorpayService()
        is_valid = service.verify_payment_signature(order_id, payment_id, signature)

        if is_valid:
            return jsonify({
                "success": True,
                "message": "Payment signature verified successfully",
                "razorpay_payment_id": payment_id,
                "razorpay_order_id": order_id
            }), 200
        else:
            return jsonify({
                "error": "Signature verification failed",
                "message": "Payment signature could not be verified",
                "success": False,
                "type": "signature_error"
            }), 400

    except ValidationError as e:
        return ErrorHandler.handle_validation_error(e)
    except Exception as e:
        logger.exception("Error verifying payment")
        return ErrorHandler.handle_generic_error(e, "verifying payment")