from models.donation import Donor, Donation, Receipt
from models.database import DatabaseConnection
from services.razorpay_service import RazorpayService
import logging
from datetime import datetime
import hashlib

logger = logging.getLogger(__name__)

class DonationService:
    """Service for handling donations with enhanced security and error handling"""

    def __init__(self):
        self.razorpay_service = RazorpayService()

    def process_donation(self, name, email, phone, amount, order_id, payment_id, signature):
        """Process a complete donation with comprehensive verification and error handling"""
        conn = None
        cursor = None

        try:
            # Start transaction
            conn = DatabaseConnection.get_connection()
            conn.autocommit = False
            cursor = conn.cursor()

            logger.info(f"Starting donation transaction - Order: {order_id}, Amount: ₹{amount}")

            # Step 1: Check for duplicate payment (idempotency)
            existing_donation = self._check_existing_donation(cursor, payment_id)
            if existing_donation:
                logger.warning(f"Duplicate payment detected: {payment_id}")
                conn.rollback()
                raise ValueError("Payment already processed")

            # Step 2: Verify payment with Razorpay AND get payment details
            payment, error = self.razorpay_service.verify_and_get_payment(order_id, payment_id, signature)
            if error:
                logger.warning(f"Payment verification failed: {error}")
                conn.rollback()
                raise ValueError(f"Payment verification failed: {error}")

            # Step 3: Validate payment amount matches requested amount
            payment_amount_rupees = payment['amount'] / 100
            if abs(payment_amount_rupees - amount) > 0.01:  # Allow small floating point differences
                logger.warning(f"Amount mismatch: Requested ₹{amount}, Paid ₹{payment_amount_rupees}")
                conn.rollback()
                raise ValueError("Payment amount mismatch")

            # Step 4: Create/update donor
            donor = self._get_or_create_donor(cursor, name, email, phone)

            # Step 5: Create donation record
            donation = Donation(
                donor_id=donor.id,
                amount=payment_amount_rupees,
                razorpay_order_id=order_id,
                razorpay_payment_id=payment_id,
                payment_status="completed"
            )
            donation.save_with_cursor(cursor)

            # Step 6: Generate and save receipt
            receipt_number = Receipt.generate_receipt_number(cursor)
            receipt = Receipt(donation_id=donation.id, receipt_number=receipt_number)
            receipt.save_with_cursor(cursor)

            # Step 7: Store additional payment metadata
            self._store_payment_metadata(cursor, donation.id, payment)

            # Commit transaction
            conn.commit()
            logger.info(f"Donation transaction COMMITTED - ID: {donation.id}, Receipt: {receipt_number}, Amount: ₹{payment_amount_rupees}")

            return {
                "donation_id": donation.id,
                "donor_id": donor.id,
                "receipt_number": receipt_number,
                "amount": payment_amount_rupees,
                "payment_id": payment_id,
                "order_id": order_id
            }

        except Exception as e:
            if conn:
                logger.warning(f"Transaction ROLLED BACK: {str(e)}")
                conn.rollback()
            raise
        finally:
            DatabaseConnection.close_connection(conn, cursor)

    def _check_existing_donation(self, cursor, payment_id):
        """Check if payment has already been processed"""
        try:
            cursor.execute(
                "SELECT id FROM donations WHERE razorpay_payment_id = %s",
                (payment_id,)
            )
            result = cursor.fetchone()
            return result[0] if result else None
        except Exception as e:
            logger.error(f"Error checking existing donation: {e}")
            return None

    def _get_or_create_donor(self, cursor, name, email, phone):
        """Get existing donor or create new one"""
        try:
            # Try to find existing donor by email
            if email:
                cursor.execute(
                    "SELECT id, full_name, email, phone FROM donors WHERE email = %s",
                    (email,)
                )
                result = cursor.fetchone()
                if result:
                    donor = Donor(id=result[0], full_name=result[1], email=result[2], phone=result[3])
                    # Update name/phone if different
                    if donor.full_name != name or donor.phone != phone:
                        cursor.execute(
                            "UPDATE donors SET full_name = %s, phone = %s, updated_at = CURRENT_TIMESTAMP WHERE id = %s",
                            (name, phone, donor.id)
                        )
                    return donor

            # Create new donor
            cursor.execute(
                "INSERT INTO donors (full_name, email, phone) VALUES (%s, %s, %s)",
                (name, email, phone)
            )
            donor_id = cursor.lastrowid

            donor = Donor(id=donor_id, full_name=name, email=email, phone=phone)
            logger.info(f"New donor created: {donor.full_name} (ID: {donor.id})")
            return donor

        except Exception as e:
            logger.error(f"Error getting/creating donor: {e}")
            raise

    def _store_payment_metadata(self, cursor, donation_id, payment_data):
        """Store additional payment metadata for auditing"""
        try:
            # Create payment_metadata table if it doesn't exist
            cursor.execute("""
                CREATE TABLE IF NOT EXISTS payment_metadata (
                    id INT AUTO_INCREMENT PRIMARY KEY,
                    donation_id INT NOT NULL,
                    razorpay_payment_id VARCHAR(255) NOT NULL,
                    payment_method VARCHAR(50),
                    card_type VARCHAR(50),
                    bank VARCHAR(100),
                    wallet VARCHAR(50),
                    vpa VARCHAR(100),
                    fee INT DEFAULT 0,
                    tax INT DEFAULT 0,
                    raw_data JSON,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (donation_id) REFERENCES donations(id) ON DELETE CASCADE,
                    UNIQUE KEY unique_payment (razorpay_payment_id)
                )
            """)

            # Extract metadata
            metadata = {
                'method': payment_data.get('method'),
                'card_id': payment_data.get('card_id'),
                'bank': payment_data.get('bank'),
                'wallet': payment_data.get('wallet'),
                'vpa': payment_data.get('vpa'),
                'fee': payment_data.get('fee'),
                'tax': payment_data.get('tax'),
                'email': payment_data.get('email'),
                'contact': payment_data.get('contact')
            }

            cursor.execute("""
                INSERT INTO payment_metadata
                (donation_id, razorpay_payment_id, payment_method, bank, wallet, vpa, fee, tax, raw_data)
                VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
            """, (
                donation_id,
                payment_data['id'],
                metadata['method'],
                metadata['bank'],
                metadata['wallet'],
                metadata['vpa'],
                metadata['fee'] or 0,
                metadata['tax'] or 0,
                str(payment_data)  # Store full payment data as JSON string
            ))

        except Exception as e:
            logger.warning(f"Failed to store payment metadata: {e}")
            # Don't fail the donation for metadata storage issues

    def get_all_donations(self):
        """Get all donations with enhanced details"""
        return Donation.find_all_with_details()

    def create_order(self, amount, currency="INR", donor_info=None):
        """Create Razorpay order with donor information"""
        # Generate receipt ID for order
        receipt_id = f"rcpt_{int(datetime.now().timestamp())}"

        notes = {}
        if donor_info:
            notes = {
                'donor_name': donor_info.get('name', ''),
                'donor_email': donor_info.get('email', ''),
                'donor_phone': donor_info.get('phone', '')
            }

        return self.razorpay_service.create_order(amount, currency, receipt_id, notes)

    def get_donation_by_payment_id(self, payment_id):
        """Get donation details by payment ID"""
        return Donation.find_by_payment_id(payment_id)

    def handle_payment_failure(self, order_id, payment_id=None, error_code=None, error_description=None):
        """Handle payment failure scenarios and store failure details"""
        try:
            # Log the failure
            logger.warning(f"Payment failure - Order: {order_id}, Payment: {payment_id}, Error: {error_code} - {error_description}")

            # Store failure details in database
            conn = None
            cursor = None
            try:
                conn = DatabaseConnection.get_connection()
                cursor = conn.cursor()

                # Get order amount if possible
                amount = None
                if order_id:
                    order = self.razorpay_service.get_order_details(order_id)
                    if order:
                        amount = order.get('amount', 0) / 100

                cursor.execute("""
                    INSERT INTO payment_failures
                    (order_id, payment_id, error_code, error_description, amount)
                    VALUES (%s, %s, %s, %s, %s)
                """, (order_id, payment_id, error_code, error_description, amount))

                conn.commit()
                logger.info(f"Payment failure recorded: Order {order_id}")

            finally:
                DatabaseConnection.close_connection(conn, cursor)

            return {
                "status": "failed",
                "order_id": order_id,
                "payment_id": payment_id,
                "error_code": error_code,
                "error_description": error_description
            }

        except Exception as e:
            logger.error(f"Error handling payment failure: {e}")
            return None

    def get_payment_status(self, order_id):
        """Get payment status for an order"""
        try:
            order = self.razorpay_service.get_order_details(order_id)
            if not order:
                return None

            payments = order.get('payments', [])
            if payments:
                latest_payment = payments[0]  # Most recent payment
                return {
                    "order_id": order_id,
                    "status": order.get('status'),
                    "payment_status": latest_payment.get('status'),
                    "payment_id": latest_payment.get('id'),
                    "amount": order.get('amount') / 100
                }

            return {
                "order_id": order_id,
                "status": order.get('status'),
                "payment_status": None,
                "amount": order.get('amount') / 100
            }

        except Exception as e:
            logger.error(f"Error getting payment status: {e}")
            return None