import razorpay
from razorpay import errors as razorpay_errors
import os
import logging
import hashlib
import hmac
from datetime import datetime, timedelta

logger = logging.getLogger(__name__)

class RazorpayService:
    """Razorpay payment service with enhanced security and live-ready features"""

    def __init__(self):
        self.key_id = os.getenv("RAZORPAY_KEY_ID")
        self.key_secret = os.getenv("RAZORPAY_KEY_SECRET")

        if not self.key_id or not self.key_secret:
            raise ValueError("Razorpay keys not configured")

        self.client = razorpay.Client(auth=(self.key_id, self.key_secret))
        self.webhook_secret = os.getenv("RAZORPAY_WEBHOOK_SECRET")  # For webhook verification

    def create_order(self, amount, currency="INR", receipt=None, notes=None):
        """Create a Razorpay order with enhanced validation"""
        try:
            # Validate amount
            if not isinstance(amount, (int, float)) or amount <= 0:
                raise ValueError("Invalid amount")

            if amount < 1:  # Minimum 1 INR
                raise ValueError("Minimum donation amount is ₹1")

            if amount > 100000:  # Maximum 1 lakh INR
                raise ValueError("Maximum donation amount is ₹1,00,000")

            # Convert amount to paise
            amount_paise = int(amount * 100)

            order_data = {
                "amount": amount_paise,
                "currency": currency,
                "payment_capture": 1,  # Auto capture payment
                "receipt": receipt or f"rcpt_{int(datetime.now().timestamp())}",
                "notes": notes or {}
            }

            order = self.client.order.create(order_data)
            logger.info(f"Razorpay order created: {order['id']}, Amount: ₹{amount}, Status: {order['status']}")

            # Validate order response
            if order.get('status') != 'created':
                raise Exception(f"Order creation failed with status: {order.get('status')}")

            return order

        except razorpay_errors.BadRequestError as e:
            logger.error(f"Razorpay bad request error: {e}")
            raise ValueError("Invalid payment data")
        except razorpay_errors.ServerError as e:
            logger.error(f"Razorpay server error: {e}")
            raise Exception("Payment gateway temporarily unavailable")
        except Exception as e:
            logger.error(f"Unexpected error creating Razorpay order: {e}")
            raise Exception("Failed to create payment order")

    def verify_payment_signature(self, order_id, payment_id, signature):
        """Verify Razorpay payment signature with enhanced validation"""
        try:
            if not all([order_id, payment_id, signature]):
                return False

            # Verify signature
            self.client.utility.verify_payment_signature({
                'razorpay_order_id': order_id,
                'razorpay_payment_id': payment_id,
                'razorpay_signature': signature
            })

            logger.info(f"Payment signature verified: Order {order_id}, Payment {payment_id}")
            return True

        except razorpay_errors.BadRequestError as e:
            logger.warning(f"Payment signature verification failed: {e}")
            return False
        except Exception as e:
            logger.error(f"Error verifying payment signature: {e}")
            return False

    def verify_and_get_payment(self, order_id, payment_id, signature):
        """Verify payment signature AND fetch payment details to prevent fake payments"""
        try:
            # First verify signature
            if not self.verify_payment_signature(order_id, payment_id, signature):
                return None, "Invalid payment signature"

            # Fetch payment details from Razorpay
            payment = self.client.payment.fetch(payment_id)

            # Validate payment details
            if payment.get('order_id') != order_id:
                logger.warning(f"Payment order mismatch: Expected {order_id}, Got {payment.get('order_id')}")
                return None, "Payment order mismatch"

            if payment.get('status') != 'captured':
                logger.warning(f"Payment not captured: Status {payment.get('status')}")
                return None, f"Payment not completed (status: {payment.get('status')})"

            if payment.get('currency') != 'INR':
                return None, "Invalid currency"

            # Verify amount is reasonable
            amount_paise = payment.get('amount', 0)
            amount_rupees = amount_paise / 100

            if amount_rupees < 1 or amount_rupees > 100000:
                return None, "Invalid payment amount"

            logger.info(f"Payment verified and captured: {payment_id}, Amount: ₹{amount_rupees}")
            return payment, None

        except razorpay_errors.BadRequestError as e:
            logger.warning(f"Payment verification failed: {e}")
            return None, "Payment verification failed"
        except Exception as e:
            logger.error(f"Error verifying payment: {e}")
            return None, "Payment verification error"

    def get_payment_details(self, payment_id):
        """Get payment details from Razorpay with error handling"""
        try:
            payment = self.client.payment.fetch(payment_id)
            return payment
        except razorpay_errors.BadRequestError as e:
            logger.warning(f"Payment not found: {payment_id}")
            return None
        except Exception as e:
            logger.error(f"Error fetching payment details: {e}")
            return None

    def get_order_details(self, order_id):
        """Get order details from Razorpay"""
        try:
            order = self.client.order.fetch(order_id)
            return order
        except razorpay_errors.BadRequestError as e:
            logger.warning(f"Order not found: {order_id}")
            return None
        except Exception as e:
            logger.error(f"Error fetching order details: {e}")
            return None

    def verify_webhook_signature(self, payload, signature, secret=None):
        """Verify Razorpay webhook signature"""
        try:
            secret = secret or self.webhook_secret
            if not secret:
                logger.warning("Webhook secret not configured")
                return False

            # Create expected signature
            expected_signature = hmac.new(
                secret.encode(),
                payload.encode(),
                hashlib.sha256
            ).hexdigest()

            # Use constant time comparison
            return hmac.compare_digest(expected_signature, signature)

        except Exception as e:
            logger.error(f"Error verifying webhook signature: {e}")
            return False

    def refund_payment(self, payment_id, amount=None, notes=None):
        """Process refund for a payment"""
        try:
            refund_data = {
                "payment_id": payment_id,
                "amount": amount,  # If None, full refund
                "notes": notes or {}
            }

            refund = self.client.payment.refund(payment_id, refund_data)
            logger.info(f"Refund processed: {refund['id']} for payment {payment_id}")
            return refund

        except Exception as e:
            logger.error(f"Error processing refund: {e}")
            return None