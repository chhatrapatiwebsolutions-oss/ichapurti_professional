import re
from html import escape
import logging

logger = logging.getLogger(__name__)

class ValidationError(Exception):
    """Custom validation error"""
    pass

class InputValidator:
    """Input validation utilities"""

    @staticmethod
    def sanitize_string(value, max_length=255):
        """Sanitize string input"""
        if not isinstance(value, str):
            return ""
        value = value.strip()
        value = value.replace('\x00', '')  # Remove null bytes
        value = ''.join(c for c in value if ord(c) >= 32 or c in '\t\n\r')  # Remove control chars
        return value[:max_length]

    @staticmethod
    def validate_email(email):
        """Validate email format"""
        if not email or not isinstance(email, str):
            raise ValidationError("Email is required")

        email = InputValidator.sanitize_string(email, 254).lower()

        # Check for consecutive dots or dots at start/end
        if '..' in email or email.startswith('.') or email.endswith('.'):
            raise ValidationError("Invalid email format")

        # Email pattern
        pattern = r'^[a-zA-Z0-9._%\+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,}$'
        if not re.match(pattern, email):
            raise ValidationError("Invalid email format")

        return email

    @staticmethod
    def validate_phone(phone):
        """Validate phone number (Indian format)"""
        if not phone or not isinstance(phone, str):
            return None

        phone = InputValidator.sanitize_string(phone, 20)
        phone_clean = re.sub(r'[\s\-()]+', '', phone)

        # Only allow digits and country code prefix
        if not re.match(r'^[\d\+]*$', phone_clean):
            raise ValidationError("Invalid phone number format")

        # Validate formats
        if re.match(r'^\d{10}$', phone_clean):
            return phone_clean
        elif re.match(r'^\+91\d{10}$', phone_clean):
            return phone_clean
        elif re.match(r'^91\d{10}$', phone_clean):
            return phone_clean

        raise ValidationError("Phone number must be 10 digits or start with +91/91")

    @staticmethod
    def validate_name(name, max_length=100):
        """Validate name field"""
        if not name or not isinstance(name, str):
            raise ValidationError("Name is required")

        name = InputValidator.sanitize_string(name, max_length)

        if len(name) < 2:
            raise ValidationError("Name must be at least 2 characters")

        # Only allow letters, numbers, spaces, hyphens, and apostrophes
        pattern = r"^[a-zA-Z0-9\s\-']+$"
        if not re.match(pattern, name):
            raise ValidationError("Name contains invalid characters")

        return name

    @staticmethod
    def validate_amount(amount):
        """Validate donation amount"""
        try:
            if isinstance(amount, str):
                if not re.match(r'^-?\d+(\.\d{1,2})?$', amount.strip()):
                    raise ValidationError("Invalid amount format")

            amount_float = float(amount)

            if amount_float < 0.01:
                raise ValidationError("Amount must be greater than ₹0.01")

            if amount_float > 100000000:  # 100 crore
                raise ValidationError("Amount cannot exceed ₹10,00,00,000")

            return round(amount_float, 2)

        except (ValueError, TypeError, OverflowError):
            raise ValidationError("Invalid amount")

    @staticmethod
    def validate_password(password):
        """Validate password strength"""
        if not password or not isinstance(password, str):
            raise ValidationError("Password is required")

        password = InputValidator.sanitize_string(password, 128)

        if len(password) < 8:
            raise ValidationError("Password must be at least 8 characters")

        has_upper = bool(re.search(r'[A-Z]', password))
        has_lower = bool(re.search(r'[a-z]', password))
        has_digit = bool(re.search(r'\d', password))

        if not (has_upper and has_lower and has_digit):
            raise ValidationError("Password must contain uppercase, lowercase, and numeric characters")

        return password

    @staticmethod
    def validate_address(address, max_length=500):
        """Validate address field"""
        if not address or not isinstance(address, str):
            return None

        address = InputValidator.sanitize_string(address, max_length)

        if len(address) < 3:
            raise ValidationError("Address must be at least 3 characters")

        # Allow alphanumeric, spaces, common punctuation
        pattern = r"^[a-zA-Z0-9\s\-,'./()#]+$"
        if not re.match(pattern, address):
            raise ValidationError("Address contains invalid characters")

        return address

    @staticmethod
    def validate_identifier(identifier, max_length=64):
        """Validate identifiers (IDs, order IDs)"""
        if not identifier or not isinstance(identifier, str):
            raise ValidationError("Identifier is required")

        identifier = InputValidator.sanitize_string(identifier, max_length)

        # Only allow alphanumeric, hyphens, underscores
        if not re.match(r'^[A-Za-z0-9_\-]+$', identifier):
            raise ValidationError("Invalid identifier format")

        return identifier

    @staticmethod
    def sanitize_for_display(value, max_length=255):
        """Sanitize and HTML-escape for safe display"""
        value = InputValidator.sanitize_string(value, max_length)
        return escape(value)