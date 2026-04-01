#!/usr/bin/env python
# Try to connect with common default passwords
import mysql.connector

passwords_to_try = [
    "",  # no password
    "password",
    "123456",
    "admin",
    "MySQL@123",
    "Mysql@123",
    "root",
    "test"
]

print("Testing common MySQL passwords...\n")
for pwd in passwords_to_try:
    try:
        conn = mysql.connector.connect(
            host='localhost',
            user='root',
            password=pwd,
            database='mysql'
        )
        print(f"✓ SUCCESS! Root password is: '{pwd}'")
        conn.close()
        exit(0)
    except Exception as e:
        print(f"✗ Tried: '{pwd}' - Failed")

print("\n❌ Could not find working password. Please check your MySQL configuration.")
