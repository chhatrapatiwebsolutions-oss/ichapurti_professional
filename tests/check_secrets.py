#!/usr/bin/env python3
"""
Test script to verify all secrets are properly loaded from .env
"""

import os
import sys
from dotenv import load_dotenv

# Set UTF-8 encoding for output
if sys.platform == "win32":
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')

# Load .env file
load_dotenv()

def check_env_vars():
    """Check that all required environment variables are set"""
    print("\n" + "="*70)
    print("ENVIRONMENT SECRETS AUDIT".center(70))
    print("="*70)
    
    required_vars = {
        "SECRET_KEY": "Flask session secret",
        "RAZORPAY_KEY_ID": "Razorpay public key",
        "RAZORPAY_KEY_SECRET": "Razorpay secret key",
        "DB_HOST": "Database host",
        "DB_USER": "Database user",
        "DB_PASSWORD": "Database password",
        "DB_NAME": "Database name",
        "ADMIN_EMAIL": "Admin email address",
        "ADMIN_DEFAULT_PASSWORD": "Admin password",
        "ADMIN_NAME": "Admin user name",
    }
    
    optional_vars = {
        "ENV": "Environment type",
    }
    
    print("\n✓ REQUIRED ENVIRONMENT VARIABLES:")
    print("-" * 70)
    all_required_set = True
    for var, description in required_vars.items():
        value = os.getenv(var)
        if value:
            # Mask sensitive values
            if var in ["SECRET_KEY", "RAZORPAY_KEY_SECRET", "DB_PASSWORD", "ADMIN_DEFAULT_PASSWORD"]:
                display_value = f"{'*' * min(len(value)-4, 10)}...{value[-4:]}"
            else:
                display_value = value[:30] + "..." if len(value) > 30 else value
            print(f"  ✅ {var:25} = {display_value}")
        else:
            print(f"  ❌ {var:25} = NOT SET (REQUIRED)")
            all_required_set = False
    
    print("\n✓ OPTIONAL ENVIRONMENT VARIABLES:")
    print("-" * 70)
    for var, description in optional_vars.items():
        value = os.getenv(var)
        if value:
            if var == "ADMIN_DEFAULT_PASSWORD":
                display_value = "*" * len(value)
            else:
                display_value = value[:30] + "..." if len(value) > 30 else value
            print(f"  ✅ {var:25} = {display_value}")
        else:
            print(f"  ⚠️  {var:25} = Not set (using defaults)")
    
    print("\n" + "="*70)
    
    if all_required_set:
        print("✅ ALL REQUIRED ENVIRONMENT VARIABLES ARE SET")
        print("="*70)
        return 0
    else:
        print("❌ MISSING REQUIRED ENVIRONMENT VARIABLES")
        print("="*70)
        print("\nPlease configure your .env file:")
        print("  1. Copy .env.example to .env")
        print("  2. Fill in all REQUIRED values")
        print("  3. Run this script again to verify")
        print("="*70 + "\n")
        return 1

def check_no_hardcoded_secrets():
    """Check that no secrets are hardcoded in source files"""
    print("\n✓ CHECKING FOR HARDCODED SECRETS IN SOURCE CODE:")
    print("-" * 70)
    
    hardcoded_secrets = []
    
    # Check for obvious hardcoded values
    suspicious_patterns = [
        ("admin123", "Hardcoded admin password"),
        ("ichapurti_secret_key", "Hardcoded SECRET_KEY"),
        ("rzp_test_", "Test Razorpay key in production"),
    ]
    
    source_files = [
        "app.py",
        "init_db.py",
        "db.py"
    ]
    
    for filename in source_files:
        filepath = os.path.join(os.path.dirname(__file__), filename)
        if os.path.exists(filepath):
            try:
                with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                    for line_num, line in enumerate(f, 1):
                        for secret_pattern, description in suspicious_patterns:
                            if secret_pattern in line and not line.strip().startswith("#"):
                                hardcoded_secrets.append({
                                    'file': filename,
                                    'line': line_num,
                                    'pattern': secret_pattern,
                                    'description': description,
                                    'content': line.strip()[:60]
                                })
            except Exception as e:
                print(f"  ⚠️  Could not read {filename}: {str(e)}")
    
    if hardcoded_secrets:
        print("❌ FOUND HARDCODED SECRETS:")
        for secret in hardcoded_secrets:
            print(f"\n  File: {secret['file']}:{secret['line']}")
            print(f"  Issue: {secret['description']}")
            print(f"  Pattern: {secret['pattern']}")
            print(f"  Line: {secret['content']}")
        return 1
    else:
        print("✅ No hardcoded secrets found in source files")
        return 0

def check_gitignore():
    """Verify .env is in .gitignore"""
    print("\n✓ CHECKING .GITIGNORE CONFIGURATION:")
    print("-" * 70)
    
    gitignore_path = os.path.join(os.path.dirname(__file__), '..', '..', '.gitignore')
    
    if os.path.exists(gitignore_path):
        with open(gitignore_path, 'r') as f:
            content = f.read()
            if '.env' in content:
                print("✅ .env is properly configured in .gitignore")
                print("   Secrets will not be accidentally committed")
                return 0
            else:
                print("❌ .env is NOT in .gitignore")
                print("   Risk: Secrets could be accidentally committed!")
                return 1
    else:
        print("⚠️  .gitignore not found")
        return 0

def main():
    print("\n[SECRETS MANAGEMENT AUDIT]\n")
    
    results = []
    
    # Check required environment variables
    results.append(("Environment Variables", check_env_vars()))
    
    # Check for hardcoded secrets
    results.append(("Hardcoded Secrets Check", check_no_hardcoded_secrets()))
    
    # Check .gitignore configuration
    results.append(("Git Ignore Configuration", check_gitignore()))
    
    # Summary
    print("\n" + "="*70)
    print("AUDIT SUMMARY".center(70))
    print("="*70)
    
    failed_checks = 0
    for check_name, result in results:
        status = "✅ PASS" if result == 0 else "❌ FAIL"
        print(f"{status}: {check_name}")
        if result != 0:
            failed_checks += 1
    
    print("="*70 + "\n")
    
    if failed_checks == 0:
        print("✅ ALL SECURITY CHECKS PASSED!")
        print("   Your application is properly configured for secrets management.\n")
        return 0
    else:
        print(f"❌ {failed_checks} SECURITY CHECK(S) FAILED")
        print("   Please fix the issues above before deploying.\n")
        return 1

if __name__ == "__main__":
    sys.exit(main())
