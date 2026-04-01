# ICHAPURTI PROFESSIONAL - DEPLOYMENT GUIDE

## ✅ Pre-Deployment Checklist

### 1. Security Configuration
- [ ] Generate strong production SECRET_KEY
  ```bash
  python -c 'import secrets; print(secrets.token_hex(32))'
  ```

- [ ] Generate strong DB password (20+ characters)
  ```bash
  python -c 'import secrets; print(secrets.token_urlsafe(20))'
  ```

- [ ] Get production Razorpay API keys from https://dashboard.razorpay.com/app/settings/api-keys
  - [ ] Razorpay Key ID (rzp_live_...)
  - [ ] Razorpay Secret Key

- [ ] Generate strong admin password
  ```bash
  python -c 'import secrets; print(secrets.token_urlsafe(12))'
  ```

### 2. Environment Setup
- [ ] Copy `.env.production` to `.env` on production server
- [ ] Update `.env` with all production secrets from Step 1
- [ ] Set `ENV=production` in `.env`
- [ ] Do NOT commit `.env` to git

### 3. SSL/TLS Configuration
- [ ] Generate or obtain SSL certificates
- [ ] Update paths in `nginx.conf` (lines 13-14):
  ```nginx
  ssl_certificate /etc/nginx/ssl/cert.pem;
  ssl_certificate_key /etc/nginx/ssl/key.pem;
  ```
- [ ] Update domain in `nginx.conf` (line 11):
  ```nginx
  server_name yourdomain.com www.yourdomain.com;
  ```

### 4. Database Setup
- [ ] Run `setup_database.sql` on production MySQL instance
  ```bash
  mysql -h your_db_host -u root -p < setup_database.sql
  ```
- [ ] Verify all tables created:
  ```bash
  mysql -h your_db_host -u root -p ichapurti_db -e "SHOW TABLES;"
  ```

### 5. Application Deployment
- [ ] Build Docker image:
  ```bash
  docker build -t ichapurti:latest .
  ```

- [ ] Start services with docker-compose:
  ```bash
  docker-compose up -d
  ```

- [ ] Verify services are running:
  ```bash
  docker-compose ps
  docker logs ichapurti_web
  docker logs ichapurti_mysql
  docker logs ichapurti_nginx
  ```

### 6. Application Initialization
- [ ] Initialize admin account:
  ```bash
  docker exec ichapurti_web python backend/init_db.py
  ```

- [ ] Verify admin login works at `https://yourdomain.com`

### 7. Testing & Validation
- [ ] [ ] Test health endpoint: `https://yourdomain.com/health`
- [ ] [ ] Test member creation: `POST /api/members`
- [ ] [ ] Test donation flow with Razorpay test mode first
- [ ] [ ] Verify rate limiting is working
- [ ] [ ] Check logs for errors: `docker logs ichapurti_web -f`
- [ ] [ ] Test admin dashboard login and access
- [ ] [ ] Verify HTTPS redirect working (HTTP → HTTPS)
- [ ] [ ] Check security headers with: `curl -I https://yourdomain.com`

### 8. Monitoring & Maintenance
- [ ] Set up log aggregation (ELK stack, CloudWatch, etc.)
- [ ] Configure backup schedule for MySQL database
- [ ] Set up health checks and alerts
- [ ] Configure log rotation
- [ ] Document emergency procedures

---

## 🚀 Quick Start Deployment

```bash
# 1. Navigate to project directory
cd /path/to/ichapurti_professional

# 2. Create production .env (use .env.production as template)
cp .env.production .env
# Edit .env with production secrets

# 3. Verify .env is in .gitignore (already configured)
grep "\.env" .gitignore

# 4. Build and start containers
docker-compose up -d

# 5. Check services
docker-compose ps

# 6. View logs
docker-compose logs -f web

# 7. Initialize admin (if first deployment)
docker-compose exec web python backend/init_db.py
```

---

## ⚠️ Critical Security Notes

### Secrets Management
- **NEVER** commit `.env` file to git (already in .gitignore)
- **NEVER** use test Razorpay keys in production
- **NEVER** share production passwords
- Rotate secrets regularly (every 90 days minimum)
- Use separate passwords for each component

### Database Security
- Use strong, unique password for root
- Regularly backup database
- Enable MySQL replication for high availability
- Use SSL for database connections if on separate servers

### Application Security
- Keep dependencies updated: `pip install --upgrade -r backend/requirements.txt`
- Monitor security advisories: https://nvd.nist.gov/
- Run regular security scans
- Review application logs for suspicious activity
- Implement WAF (Web Application Firewall) if possible

### Web Server Security
- Keep nginx updated
- Enable ModSecurity for nginx if available
- Monitor application performance and uptime
- Set up automated alerts for errors

---

## � Security Configuration (NEW)

### Production Security Features

The application includes comprehensive security hardening for production environments:

#### 1. **DEBUG Mode Control**
- **Development**: DEBUG mode is automatically enabled (auto-reload, detailed errors)
- **Production**: DEBUG mode is FORCED to `False` (see app.py `if __name__ == "__main__"`)
- No debug information exposed to users
- Exceptions are logged but not displayed

**Verification:**
```bash
# Check Flask app settings
curl -I https://yourdomain.com/health
# Should NOT show Flask debug toolbar or detailed errors
```

#### 2. **CORS (Cross-Origin Resource Sharing) - Restricted**
Configuration in `backend/config.py`:

**Development Mode:**
```python
ALLOWED_ORIGINS = ['http://localhost:5000', 'http://localhost:80', 'http://127.0.0.1:5000']
```

**Production Mode:**
```python
ALLOWED_ORIGINS = [os.getenv('ALLOWED_ORIGIN', 'https://yourdomain.com')]
```

**Security Headers Added:**
- `Access-Control-Allow-Origin`: Only configured origins
- `Access-Control-Allow-Credentials`: true (for session cookies)
- `Access-Control-Allow-Methods`: GET, POST, PUT, DELETE, OPTIONS
- CORS preflight (OPTIONS) requests properly handled

**Deployment:**
Add to `.env`:
```env
ALLOWED_ORIGIN=https://yourdomain.com
```

#### 3. **Sensitive Configuration - All Environment-Based**
✅ **NEVER hardcoded:**
- Database password (DB_PASSWORD)
- Admin password (ADMIN_DEFAULT_PASSWORD)
- Razorpay API keys (RAZORPAY_KEY_ID, RAZORPAY_KEY_SECRET)
- Flask secret key (SECRET_KEY)

All loaded from `.env` file which is:
- Not committed to git (in `.gitignore`)
- Not included in Docker images (in `.dockerignore`)

**Verification:**
```bash
# Scan for hardcoded passwords
grep -r "password" backend/ --exclude-dir=__pycache__
grep -r "SECRET" backend/ --exclude-dir=__pycache__

# Should only show references to os.getenv() - no actual values
```

#### 4. **Additional Security Headers (Production)**
Automatically set in `after_request` handler:

| Header | Value | Purpose |
|--------|-------|---------|
| `X-Content-Type-Options` | nosniff | Prevent MIME sniffing |
| `X-Frame-Options` | DENY | Prevent clickjacking |
| `Strict-Transport-Security` | max-age=31536000 | Enforce HTTPS |
| `Content-Security-Policy` | restricted | Prevent XSS attacks |
| `Referrer-Policy` | strict-origin-when-cross-origin | Privacy control |

#### 5. **Session Security**
| Setting | Development | Production |
|---------|-------------|-----------|
| HTTPONLY | False | True |
| SECURE | False | True |
| SAMESITE | Lax | Strict |
| Lifetime | 24 hours | 30 minutes |

#### 6. **HTTPS Enforcement**
- Automatic redirect HTTP → HTTPS in production
- Respects `X-Forwarded-Proto` header (for reverse proxies like Nginx)
- HSTS header for browser-level enforcement

---



### Required Production Variables
| Variable | Description | Example |
|----------|-------------|---------|
| `SECRET_KEY` | Flask session key | 64 hex characters |
| `ENV` | Environment mode | `production` |
| `RAZORPAY_KEY_ID` | Razorpay public key | `rzp_live_xxx` |
| `RAZORPAY_KEY_SECRET` | Razorpay secret key | Long alphanumeric string |
| `DB_HOST` | MySQL host | `mysql` or IP address |
| `DB_USER` | MySQL user | `root` |
| `DB_PASSWORD` | MySQL password | Strong string |
| `DB_NAME` | Database name | `ichapurti_db` |
| `ADMIN_EMAIL` | Admin email | `admin@ichapurti.org` |
| `ADMIN_DEFAULT_PASSWORD` | Initial admin password | Strong string |
| `ADMIN_NAME` | Admin display name | `Administrator` |

---

## 🔍 Troubleshooting

### Docker Logs
```bash
# View web application logs
docker logs ichapurti_web

# View MySQL logs
docker logs ichapurti_mysql

# View nginx logs
docker logs ichapurti_nginx

# Follow logs in real-time
docker compose logs -f
```

### Common Issues

**Issue: "Can't connect to MySQL server"**
- Verify DB_HOST is correct (use 'mysql' in Docker)
- Check MySQL container is running: `docker ps`
- Check MySQL health: `docker logs ichapurti_mysql`

**Issue: "Razorpay key not configured"**
- Verify RAZORPAY_KEY_ID and RAZORPAY_KEY_SECRET in .env
- Ensure using production keys (rzp_live_xxx)
- Restart web container: `docker restart ichapurti_web`

**Issue: "SSL certificate not found"**
- Check certificate paths in nginx.conf
- Verify files exist at `/etc/nginx/ssl/`
- Container path: `/etc/nginx/ssl/cert.pem`

**Issue: "502 Bad Gateway"**
- Check if web container is running
- Review web container logs
- Check if port 5000 is open internally

---

## 📞 Support & Escalation

For issues:
1. Check application logs first
2. Review this deployment guide
3. Verify environment variables
4. Check Docker container status
5. Contact development team if unresolved

---

## 🔐 Post-Deployment Security Steps

1. **Change admin password immediately** after first login
2. **Enable two-factor authentication** if supported
3. **Review and restrict database access**
4. **Set up intrusion detection**
5. **Enable automated backups** with verification
6. **Configure SSL certificate renewal** (if using Let's Encrypt)
7. **Set up monitoring and alerting** for:
   - Application errors
   - Database performance
   - Disk space
   - Memory usage
   - Network traffic
8. **Schedule security audits** quarterly
9. **Implement disaster recovery plan**
10. **Document all deployment decisions**
