import mysql.connector
import os
from dotenv import load_dotenv
from werkzeug.security import generate_password_hash

load_dotenv()

def init_tables():
    """Initialize database tables"""
    try:
        conn = mysql.connector.connect(
            host=os.getenv("DB_HOST"),
            user=os.getenv("DB_USER"),
            password=os.getenv("DB_PASSWORD"),
            database=os.getenv("DB_NAME")
        )
        cursor = conn.cursor()
        
        # Disable foreign key checks
        print("Creating/checking database tables...")
        cursor.execute("SET FOREIGN_KEY_CHECKS = 0")
        conn.commit()
        
        # Drop dependent tables
        cursor.execute("DROP TABLE IF EXISTS member_logins")
        cursor.execute("DROP TABLE IF EXISTS members")
        conn.commit()
        print("✓ Dropped old tables (if existed)")
        
        # Enable foreign key checks
        cursor.execute("SET FOREIGN_KEY_CHECKS = 1")
        conn.commit()
        
        # Create admins table (must_change_password column added in later versions)
        create_admins_table = """
        CREATE TABLE IF NOT EXISTS admins (
            id INT AUTO_INCREMENT PRIMARY KEY,
            email VARCHAR(255) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            name VARCHAR(255),
            must_change_password BOOLEAN NOT NULL DEFAULT FALSE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        )
        """
        cursor.execute(create_admins_table)
        conn.commit()
        print("✓ Admins table verified")
        # make sure the column exists on older installations
        cursor.execute("SHOW COLUMNS FROM admins LIKE 'must_change_password'")
        if cursor.fetchone() is None:
            print("Adding must_change_password column to existing admins table...")
            cursor.execute(
                "ALTER TABLE admins ADD COLUMN must_change_password BOOLEAN NOT NULL DEFAULT FALSE"
            )
            conn.commit()
            print("✓ Column added")
        
        # Create members table with correct schema
        create_members_table = """
        CREATE TABLE members (
            id INT AUTO_INCREMENT PRIMARY KEY,
            name VARCHAR(255) NOT NULL,
            email VARCHAR(255) NOT NULL,
            phone VARCHAR(20),
            address TEXT,
            joined DATE,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        )
        """
        cursor.execute(create_members_table)
        conn.commit()
        print("✓ Members table created with correct schema")
        
        # Create donors table
        create_donors_table = """
        CREATE TABLE IF NOT EXISTS donors (
            id INT AUTO_INCREMENT PRIMARY KEY,
            full_name VARCHAR(255) NOT NULL,
            email VARCHAR(255),
            phone VARCHAR(20),
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
        )
        """
        cursor.execute(create_donors_table)
        conn.commit()
        print("✓ Donors table verified")
        
        # Create donations table
        create_donations_table = """
        CREATE TABLE IF NOT EXISTS donations (
            id INT AUTO_INCREMENT PRIMARY KEY,
            donor_id INT,
            amount DECIMAL(10, 2) NOT NULL,
            razorpay_order_id VARCHAR(255),
            razorpay_payment_id VARCHAR(255),
            payment_status VARCHAR(50) DEFAULT 'pending',
            donated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            FOREIGN KEY (donor_id) REFERENCES donors(id) ON DELETE CASCADE
        )
        """
        cursor.execute(create_donations_table)
        conn.commit()
        print("✓ Donations table verified")
        
        # Create receipts table
        create_receipts_table = """
        CREATE TABLE IF NOT EXISTS receipts (
            id INT AUTO_INCREMENT PRIMARY KEY,
            donation_id INT NOT NULL,
            receipt_number VARCHAR(50) UNIQUE NOT NULL,
            generated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
            FOREIGN KEY (donation_id) REFERENCES donations(id) ON DELETE CASCADE,
            UNIQUE KEY unique_receipt_number (receipt_number)
        )
        """
        cursor.execute(create_receipts_table)
        conn.commit()
        print("✓ Receipts table created")
        
        # Donations table should already exist in the database
        # If it doesn't, the Flask app will handle it gracefully
        print("✓ All donation-related tables verified")
        
        # Load admin email from environment for existence check
        admin_email_env = os.getenv("ADMIN_EMAIL")
        # Check if default admin exists using configured admin email
        if admin_email_env:
            cursor.execute("SELECT * FROM admins WHERE email = %s", (admin_email_env,))
        else:
            cursor.execute("SELECT * FROM admins LIMIT 1")
        admin = cursor.fetchone()
        
        if not admin:
            # Load admin credentials from environment variables (ALL REQUIRED)
            admin_email = os.getenv("ADMIN_EMAIL")
            admin_password = os.getenv("ADMIN_DEFAULT_PASSWORD")
            admin_name = os.getenv("ADMIN_NAME")
            
            # Validate all admin credentials are set
            if not admin_email:
                print("\n❌ ERROR: ADMIN_EMAIL not set in .env")
                print("   Please set ADMIN_EMAIL in your .env file")
                print("   Example: ADMIN_EMAIL=admin@ichapurti.org")
                raise ValueError("ADMIN_EMAIL is required in .env file")
            
            if not admin_name:
                print("\n❌ ERROR: ADMIN_NAME not set in .env")
                print("   Please set ADMIN_NAME in your .env file")
                print("   Example: ADMIN_NAME=Administrator")
                raise ValueError("ADMIN_NAME is required in .env file")
            
            if not admin_password:
                print("\n❌ ERROR: ADMIN_DEFAULT_PASSWORD not set in .env")
                print("   Please set ADMIN_DEFAULT_PASSWORD in your .env file")
                print("   Example: ADMIN_DEFAULT_PASSWORD=SecurePass123")
                raise ValueError("ADMIN_DEFAULT_PASSWORD is required in .env file")
            
            # All admin secrets validated - proceed with hashing
            default_password_hash = generate_password_hash(admin_password)
            # new column ensures first login triggers password change
            insert_query = "INSERT INTO admins (email, password_hash, name, must_change_password) VALUES (%s, %s, %s, %s)"
            cursor.execute(insert_query, (admin_email, default_password_hash, admin_name, True))
            conn.commit()
            print("✓ Default admin created:")
            print(f"  EMAIL: {admin_email}")
            print("  PASSWORD: *** (loaded from ADMIN_DEFAULT_PASSWORD in .env)")
        else:
            print("✓ Admin user already exists")
        
        cursor.close()
        conn.close()
        print("\n✅ Database initialization complete!")
        
    except Exception as e:
        print(f"❌ Database initialization error: {str(e)}")
        print("Make sure your MySQL database is running and credentials are correct")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    init_tables()
