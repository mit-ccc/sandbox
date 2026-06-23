"""Configuration for the application."""

import os

import redis


class Config:
    # Flask
    SECRET_KEY = os.environ.get("SECRET_KEY", "")

    # Database
    SQLALCHEMY_DATABASE_URI = os.environ.get("DATABASE_URL", "sqlite:///:memory:")
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Only preload embeddings for web/worker containers
    PRELOAD_EMBEDDINGS = os.environ.get("PRELOAD_EMBEDDINGS", "false").lower() == "true"

    # Logging
    LOG_LEVEL = os.environ.get("LOG_LEVEL", "INFO").upper()

    # Rate Limiting - Use memory storage by default, Redis optionally via env var
    RATELIMIT_STORAGE_URI = os.environ.get("REDIS_URL", "memory://")
    RATELIMIT_DEFAULT = "1000 per day, 100 per hour"
    RATELIMIT_HEADERS_ENABLED = True

    # Security
    CORS_ORIGINS = os.environ.get("CORS_ORIGINS", "*")
    SECURITY_PASSWORD_SALT = os.environ.get("SECURITY_PASSWORD_SALT", "")
    SECURITY_REGISTERABLE = True
    SECURITY_CONFIRMABLE = False  # Disable email confirmation for now
    SECURITY_RECOVERABLE = True
    SECURITY_CHANGEABLE = True
    SECURITY_PASSWORD_HASH = "bcrypt"
    SECURITY_POST_LOGIN_VIEW = "/dashboard/"
    SECURITY_POST_LOGOUT_VIEW = "/admin/"
    SECURITY_URL_PREFIX = "/admin"
    SECURITY_LOGIN_URL = "/login"
    SECURITY_LOGOUT_URL = "/logout"
    SECURITY_LOGIN_USER_TEMPLATE = "security/login_user.html"
    SECURITY_REGISTER_USER_TEMPLATE = "security/register_user.html"
    SECURITY_FORGOT_PASSWORD_TEMPLATE = "security/forgot_password.html"
    SECURITY_RESET_PASSWORD_TEMPLATE = "security/reset_password.html"
    SECURITY_TRACKABLE = True
    SECURITY_DEFAULT_REMEMBER_ME = True

    # Mail
    MAIL_SERVER = os.environ.get("MAIL_SERVER", "smtp.gmail.com")
    MAIL_PORT = int(os.environ.get("MAIL_PORT", "587"))
    MAIL_USE_TLS = True
    MAIL_USERNAME = os.environ.get("MAIL_USERNAME")
    MAIL_PASSWORD = os.environ.get("MAIL_PASSWORD")

    # Flask-Session config
    SESSION_TYPE = "redis"
    SESSION_REDIS = redis.Redis.from_url(
        os.environ.get("REDIS_URL", "redis://redis:6379/0")
    )

    # In development on http://localhost, secure cookies are not sent by browsers.
    # Set these to False then so the session cookie is accepted when using HTTP locally.
    SESSION_COOKIE_SECURE = os.environ.get("FLASK_ENV") != "development"
    REMEMBER_COOKIE_SECURE = os.environ.get("FLASK_ENV") != "development"

    # Forage
    PUBLIC_CORPUS_EMAIL = os.environ.get("PUBLIC_CORPUS_EMAIL")

    # AWS
    AWS_REGION = os.environ.get("AWS_REGION")
    OPENAI_API_KEY_SECRET_NAME = os.environ.get("OPENAI_API_KEY_SECRET_NAME")
