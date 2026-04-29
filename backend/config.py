import os
from dotenv import load_dotenv
from datetime import timedelta

load_dotenv()

class Config:
    """Base configuration class"""
    # Security settings
    DEBUG = False
    TESTING = False

    # JWT settings
    JWT_SECRET_KEY = os.getenv("SECRET_KEY")
    JWT_ACCESS_TOKEN_EXPIRE = timedelta(minutes=30)

    RAZORPAY_KEY_ID = os.getenv("RAZORPAY_KEY_ID")
    RAZORPAY_KEY_SECRET = os.getenv("RAZORPAY_KEY_SECRET")

    DB_HOST = os.getenv("DB_HOST")
    DB_USER = os.getenv("DB_USER")
    DB_PASSWORD = os.getenv("DB_PASSWORD")
    DB_NAME = os.getenv("DB_NAME")

    ADMIN_USERNAME = os.getenv("ADMIN_USERNAME")
    ADMIN_PASSWORD = os.getenv("ADMIN_PASSWORD")

    # CORS - Allow requests from same origin and localhost
    ALLOWED_ORIGINS = ['http://localhost:5000', 'http://localhost:80', 'http://127.0.0.1:5000']


class ProductionConfig(Config):
    """Production configuration with hardened security settings"""
    DEBUG = False
    TESTING = False

    # JWT settings for production - shorter token expiry
    JWT_ACCESS_TOKEN_EXPIRE = timedelta(minutes=15)
    PERMANENT_SESSION_LIFETIME = timedelta(minutes=30)

    # CORS - Restrict to configured domain only in production
    # Should be set via environment variable in production
    ALLOWED_ORIGINS = [os.getenv('ALLOWED_ORIGIN', 'https://yourdomain.com')]

