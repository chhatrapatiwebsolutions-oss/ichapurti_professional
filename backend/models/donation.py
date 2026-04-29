from models.database import DatabaseConnection
import logging
from datetime import datetime

logger = logging.getLogger(__name__)

class Donor:
    """Donor model"""

    def __init__(self, id=None, full_name=None, email=None, phone=None,
                 created_at=None, updated_at=None):
        self.id = id
        self.full_name = full_name
        self.email = email
        self.phone = phone
        self.created_at = created_at
        self.updated_at = updated_at

    def save(self):
        """Save donor to database"""
        conn = None
        cursor = None
        try:
            conn = DatabaseConnection.get_connection()
            cursor = conn.cursor()

            cursor.execute(
                "INSERT INTO donors (full_name, email, phone) VALUES (%s, %s, %s)",
                (self.full_name, self.email, self.phone)
            )
            self.id = cursor.lastrowid

            conn.commit()
            logger.info(f"Donor saved: {self.full_name}")

        except Exception as e:
            if conn:
                conn.rollback()
            logger.error(f"Error saving donor: {e}")
            raise
        finally:
            DatabaseConnection.close_connection(conn, cursor)


class Donation:
    """Donation model"""

    def __init__(self, id=None, donor_id=None, amount=None, razorpay_order_id=None,
                 razorpay_payment_id=None, payment_status="pending", donated_at=None,
                 created_at=None, updated_at=None):
        self.id = id
        self.donor_id = donor_id
        self.amount = amount
        self.razorpay_order_id = razorpay_order_id
        self.razorpay_payment_id = razorpay_payment_id
        self.payment_status = payment_status
        self.donated_at = donated_at
        self.created_at = created_at
        self.updated_at = updated_at

    @classmethod
    def find_all_with_details(cls):
        """Find all donations with donor and receipt info"""
        conn = None
        cursor = None
        try:
            conn = DatabaseConnection.get_connection()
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
            results = cursor.fetchall()

            return results

        except Exception as e:
            logger.error(f"Error finding donations with details: {e}")
            raise
        finally:
            DatabaseConnection.close_connection(conn, cursor)

    def save_with_cursor(self, cursor):
        """Save donation to database using provided cursor"""
        try:
            cursor.execute(
                "INSERT INTO donations (donor_id, amount, razorpay_order_id, razorpay_payment_id, payment_status) VALUES (%s, %s, %s, %s, %s)",
                (self.donor_id, self.amount, self.razorpay_order_id, self.razorpay_payment_id, self.payment_status)
            )
            self.id = cursor.lastrowid

            logger.info(f"Donation saved: ID {self.id}, Amount ₹{self.amount}")

        except Exception as e:
            logger.error(f"Error saving donation: {e}")
            raise

    @classmethod
    def find_by_payment_id(cls, payment_id):
        """Find donation by Razorpay payment ID"""
        conn = None
        cursor = None
        try:
            conn = DatabaseConnection.get_connection()
            cursor = conn.cursor(dictionary=True)

            cursor.execute("""
                SELECT d.*, do.full_name, do.email, do.phone, r.receipt_number
                FROM donations d
                LEFT JOIN donors do ON d.donor_id = do.id
                LEFT JOIN receipts r ON d.id = r.donation_id
                WHERE d.razorpay_payment_id = %s
            """, (payment_id,))

            result = cursor.fetchone()
            if result:
                return result
            return None

        except Exception as e:
            logger.error(f"Error finding donation by payment ID: {e}")
            raise
        finally:
            DatabaseConnection.close_connection(conn, cursor)


class Receipt:
    """Receipt model"""

    def __init__(self, id=None, donation_id=None, receipt_number=None,
                 generated_at=None, created_at=None, updated_at=None):
        self.id = id
        self.donation_id = donation_id
        self.receipt_number = receipt_number
        self.generated_at = generated_at
        self.created_at = created_at
        self.updated_at = updated_at

    @classmethod
    def generate_receipt_number(cls, cursor):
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
            logger.error(f"Error generating receipt number: {e}")
            raise

    def save_with_cursor(self, cursor):
        """Save receipt to database using provided cursor"""
        try:
            cursor.execute(
                "INSERT INTO receipts (donation_id, receipt_number) VALUES (%s, %s)",
                (self.donation_id, self.receipt_number)
            )
            self.id = cursor.lastrowid

            logger.info(f"Receipt saved: {self.receipt_number}")

        except Exception as e:
            logger.error(f"Error saving receipt: {e}")
            raise