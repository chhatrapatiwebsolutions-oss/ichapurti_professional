# Test Files

This directory contains utility and test scripts for the Ichapurti Professional project. These scripts are **NOT** included in the Docker production build.

## ⚠️ Important
These test files are **NOT executed in production** or Docker containers. They are development and debugging utilities only.

## Test Scripts

### 1. `test_mysql_password.py`
**Purpose:** Try common default MySQL passwords to troubleshoot database connection issues.

**Usage:**
```bash
python tests/test_mysql_password.py
```

**When to use:** If you're getting "Access denied" errors when connecting to MySQL.

---

### 2. `find_mysql_password.py`
**Purpose:** MySQL connection troubleshooter that attempts to find your MySQL root password.

**Usage:**
```bash
python tests/find_mysql_password.py
```

**When to use:** First time setup - helps identify your MySQL password so you can configure `.env` correctly.

---

### 3. `test_rate_limiting.py`
**Purpose:** Tests the rate limiting functionality on protected API endpoints.

**Usage:**
```bash
# From backend directory
cd backend
cd ..
python tests/test_rate_limiting.py
```

**Requirements:**
- Backend server must be running (`python backend/app.py`)
- Tests endpoints: admin login, create order, verify payment

**What it tests:**
- Admin login (3 requests/minute limit)
- Create order (5 requests/minute limit)
- Verify payment (10 requests/minute limit)

---

### 4. `test_validation.py`
**Purpose:** Demonstrates all input validation and sanitization functions.

**Usage:**
```bash
cd backend
python ../tests/test_validation.py
```

**What it tests:**
- String sanitization
- Email validation
- Phone number validation
- Name validation
- Amount validation
- Password validation
- Address validation

---

### 5. `check_secrets.py`
**Purpose:** Audits environment secrets and checks for hardcoded credentials.

**Usage:**
```bash
cd backend
python ../tests/check_secrets.py
```

**What it checks:**
- ✓ All required environment variables are set
- ✓ No secrets are hardcoded in source files
- ✓ .env is properly in .gitignore
- ✓ Sensitive values are properly masked

---

## Running Tests

All test files are executable:
```bash
# From project root, run any test script
python tests/test_mysql_password.py
python tests/find_mysql_password.py
python tests/test_rate_limiting.py
python tests/test_validation.py
python tests/check_secrets.py
```

## Security Notes

✅ **These files are excluded from production:**
- Not included in Docker images (see `.dockerignore`)
- Not copied to production servers
- Test code never runs in production environment

🔒 **These scripts are safe for development:**
- They only connect to localhost
- They only read/check configuration
- No data is modified
- Safe for developers to use locally

⚠️ **Never copy these files to production servers.**

---

## Troubleshooting

**"Module not found" errors?**
- Make sure you have installed dependencies: `pip install -r backend/requirements.txt`

**"Connection refused" errors?**
- Make sure MySQL is running (for password tests)
- Make sure Flask backend is running (for rate limiting tests)

**"AttributeError" for validation functions?**
- Run validation tests from the correct directory with proper Python path setup

---

## Contact
For issues with test scripts, check the backend `app.py` to ensure the tested functions exist and haven't changed.
