#!/usr/bin/env python
"""
Rate Limiting Test Script
Tests the rate limiting functionality on protected endpoints
"""

import requests
import time
import sys
from typing import Tuple
from datetime import datetime

BASE_URL = "http://localhost:5000"

class RateLimitTester:
    def __init__(self, base_url=BASE_URL):
        self.base_url = base_url
        self.session = requests.Session()
    
    def test_endpoint(self, endpoint: str, method: str = "POST", 
                     data: dict = None, limit: int = 5, 
                     endpoint_name: str = None) -> Tuple[int, int]:
        """
        Test rate limiting on an endpoint
        
        Args:
            endpoint: API endpoint path
            method: HTTP method (GET, POST, etc.)
            data: Request payload
            limit: Expected rate limit (requests per minute)
            endpoint_name: Display name for endpoint
            
        Returns:
            Tuple of (successful_requests, failed_requests)
        """
        endpoint_name = endpoint_name or endpoint
        url = f"{self.base_url}{endpoint}"
        
        print(f"\n{'='*70}")
        print(f"Testing: {endpoint_name}")
        print(f"Rate Limit: {limit} requests per minute")
        print(f"{'='*70}")
        
        successful = 0
        failed = 0
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "RateLimitTester/1.0"
        }
        
        # Make limit + 2 requests to trigger rate limit
        for i in range(limit + 2):
            try:
                if method == "POST":
                    response = self.session.post(url, json=data or {}, headers=headers)
                else:
                    response = self.session.get(url, headers=headers)
                
                request_num = i + 1
                status = response.status_code
                
                # Extract rate limit headers
                rate_limit = response.headers.get('RateLimit-Limit', 'N/A')
                remaining = response.headers.get('RateLimit-Remaining', 'N/A')
                reset_time = response.headers.get('RateLimit-Reset', 'N/A')
                
                # Format timestamp
                timestamp = datetime.now().strftime("%H:%M:%S")
                
                if status == 429:
                    # Rate limited
                    print(f"  [{timestamp}] Request {request_num}: ❌ RATE LIMITED (429)")
                    print(f"      RateLimit-Limit: {rate_limit}")
                    print(f"      RateLimit-Remaining: {remaining}")
                    failed += 1
                
                elif status in [200, 201]:
                    # Success
                    print(f"  [{timestamp}] Request {request_num}: ✅ SUCCESS ({status})")
                    print(f"      RateLimit-Limit: {rate_limit}")
                    print(f"      RateLimit-Remaining: {remaining}")
                    successful += 1
                
                elif status == 400:
                    # Bad request (validation error)
                    print(f"  [{timestamp}] Request {request_num}: ⚠️  VALIDATION ERROR (400)")
                    print(f"      RateLimit-Limit: {rate_limit}")
                    print(f"      RateLimit-Remaining: {remaining}")
                    successful += 1  # Count as successful for rate limit purposes
                
                else:
                    # Other error
                    print(f"  [{timestamp}] Request {request_num}: ⚠️  ERROR ({status})")
                    print(f"      RateLimit-Limit: {rate_limit}")
                    print(f"      RateLimit-Remaining: {remaining}")
                    successful += 1
                
                # Small delay between requests
                time.sleep(0.1)
            
            except requests.exceptions.ConnectionError:
                print(f"  Request {i+1}: ❌ CONNECTION ERROR - Server not running?")
                failed += 1
            except Exception as e:
                print(f"  Request {i+1}: ❌ ERROR - {str(e)}")
                failed += 1
        
        print(f"\nResult Summary:")
        print(f"  Successful requests: {successful}")
        print(f"  Rate limited: {failed}")
        print(f"  Expected rate limit to trigger: {'✅ YES' if failed > 0 else '❌ NO'}")
        
        return successful, failed
    
    def run_all_tests(self):
        """Run rate limiting tests on all protected endpoints"""
        print("\n" + "🚦 RATE LIMITING TEST SUITE 🚦".center(70))
        print("Testing Flask-Limiter on protected API endpoints\n")
        
        results = {}
        
        # Test 1: Admin Login - 3 per minute
        results["admin_login"] = self.test_endpoint(
            endpoint="/api/admin/login",
            data={"email": "test@example.com", "password": "TestPass123"},
            limit=3,
            endpoint_name="Admin Login (3/min)"
        )
        
        # Test 2: Create Order - 5 per minute
        results["create_order"] = self.test_endpoint(
            endpoint="/api/create-order",
            data={"amount": 100},
            limit=5,
            endpoint_name="Create Order (5/min)"
        )
        
        # Test 3: Verify Payment - 10 per minute
        results["verify_payment"] = self.test_endpoint(
            endpoint="/api/verify-payment",
            data={
                "razorpay_order_id": "order_test_123",
                "razorpay_payment_id": "pay_test_123",
                "razorpay_signature": "sig_test_123"
            },
            limit=10,
            endpoint_name="Verify Payment (10/min)"
        )
        
        # Print summary
        self.print_summary(results)
    
    def print_summary(self, results: dict):
        """Print test summary"""
        print("\n" + "="*70)
        print("TEST SUMMARY".center(70))
        print("="*70)
        
        total_successful = 0
        total_failed = 0
        tests_passed = 0
        tests_total = len(results)
        
        for test_name, (successful, failed) in results.items():
            total_successful += successful
            total_failed += failed
            
            # Test passes if rate limit was triggered (failed > 0)
            if failed > 0:
                tests_passed += 1
                status = "✅ PASS"
            else:
                status = "❌ FAIL"
            
            print(f"{test_name:20} {status}")
        
        print("-" * 70)
        print(f"Overall: {tests_passed}/{tests_total} tests passed")
        print(f"Total successful requests: {total_successful}")
        print(f"Total rate limit hits: {total_failed}")
        print("="*70)
        
        if tests_passed == tests_total:
            print("\n✅ ALL TESTS PASSED - Rate limiting is working correctly!")
            return 0
        else:
            print(f"\n❌ {tests_total - tests_passed} TEST(S) FAILED")
            print("Make sure the server is running and endpoints are accessible.")
            return 1

def main():
    """Main entry point"""
    print("\nRate Limiting Test Suite")
    print("=" * 70)
    print(f"Testing endpoint: {BASE_URL}")
    print("=" * 70)
    
    # Check if server is running
    try:
        response = requests.get(f"{BASE_URL}/health", timeout=2)
        if response.status_code == 200:
            print("✓ Server is running")
        else:
            print("⚠ Server responded but health check failed")
    except requests.exceptions.ConnectionError:
        print("\n❌ ERROR: Cannot connect to server")
        print(f"   Make sure the server is running on {BASE_URL}")
        print("\n   To start the server:")
        print("   cd app/backend")
        print("   python app.py")
        return 1
    except Exception as e:
        print(f"⚠ Warning: {str(e)}")
    
    # Run tests
    tester = RateLimitTester(BASE_URL)
    exit_code = tester.run_all_tests()
    
    return exit_code

if __name__ == "__main__":
    sys.exit(main())
