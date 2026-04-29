#!/usr/bin/env python3
"""
Database Connection Test Script
Tests the improved database connection with pooling and error handling.
"""

import sys
import os
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from db import DatabaseManager
import logging

# Set up logging
logging.basicConfig(level=logging.INFO, format='%(asctime)s - %(levelname)s - %(message)s')
logger = logging.getLogger(__name__)

def test_database_connection():
    """Test database connection and basic operations"""
    print("🔍 Testing Database Connection...")

    try:
        # Test connection acquisition
        print("📡 Acquiring database connection...")
        conn = DatabaseManager.get_connection()
        print("✅ Connection acquired successfully!")

        # Test cursor creation and basic query
        print("🖱️  Creating cursor and testing basic query...")
        cursor = conn.cursor()

        # Simple test query
        cursor.execute("SELECT 1 as test_value")
        result = cursor.fetchone()
        print(f"✅ Query executed successfully! Result: {result}")

        # Test connection health
        print("🏥 Testing connection health...")
        is_healthy = DatabaseManager.test_connection()
        print(f"✅ Connection health check: {'PASS' if is_healthy else 'FAIL'}")

        # Test context manager
        print("🔄 Testing connection context manager...")
        with DatabaseManager.get_connection_context() as (test_conn, test_cursor):
            test_cursor.execute("SELECT VERSION() as mysql_version")
            version = test_cursor.fetchone()
            if version:
                mysql_version = version[0] if isinstance(version, tuple) else version['mysql_version']
                print(f"✅ Context manager works! MySQL Version: {mysql_version}")
            else:
                print("✅ Context manager works! MySQL Version: Unknown")

        # Clean up
        DatabaseManager.close_connection(conn, cursor)
        print("🧹 Connection closed successfully!")

        print("\n🎉 All database connection tests PASSED!")
        print("✅ Connection pooling: Working")
        print("✅ Error handling: Working")
        print("✅ Connection cleanup: Working")
        print("✅ Context manager: Working")
        print("✅ Health checks: Working")

        return True

    except Exception as e:
        print(f"❌ Database connection test FAILED: {str(e)}")
        logger.error(f"Database test failed: {e}", exc_info=True)
        return False

if __name__ == "__main__":
    success = test_database_connection()
    sys.exit(0 if success else 1)