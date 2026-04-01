#!/usr/bin/env python
"""
MySQL Connection Troubleshooter
Run this to find your MySQL root password
"""
import mysql.connector
import sys

print("=" * 60)
print("MySQL Connection Troubleshooter")
print("=" * 60)

# List of passwords to try
passwords = [
    "",
    "root",
    "password",
    "123456",
    "admin",
    "test",
    "kartik",
    "Kartik",
    "Kartik@123",
    "kartik123",
    "Kartik@099",
    "kartik099",
    "MySQL@123",
    "Admin@123",
    "Ichapurti@123",
]

print("\nTrying to connect to MySQL as root...\n")

for pwd in passwords:
    try:
        conn = mysql.connector.connect(
            host='localhost',
            user='root',
            password=pwd,
            database='mysql'
        )
        
        # If we get here, connection successful!
        print(f"\n✓✓✓ SUCCESS! ✓✓✓")
        print(f"MySQL root password is: '{pwd}'")
        print("\nNow run:")
        print("  1. Open .env file")
        print(f"  2. Change DB_PASSWORD to: {pwd}")
        print("  3. Save and restart the backend")
        
        # Show some info
        cursor = conn.cursor()
        cursor.execute("SELECT VERSION()")
        version = cursor.fetchone()
        print(f"\nMySQL Version: {version[0]}")
        
        cursor.execute("SHOW DATABASES LIKE 'ichapurti%'")
        databases = cursor.fetchall()
        if databases:
            print(f"ichapurti database found: ✓")
        else:
            print("Warning: ichapurti database not found")
        
        cursor.close()
        conn.close()
        sys.exit(0)
        
    except mysql.connector.Error as e:
        # Silently fail and try next password
        pass

print("\n✗ None of the common passwords worked!")
print("\nPlease try these steps:")
print("  1. Open MySQL Workbench")
print("  2. Double-click on your MySQL connection")
print("  3. Look at the connection settings - note the password")
print("  4. Update the DB_PASSWORD in .env file with that password")
print("  5. Restart the Python app")
