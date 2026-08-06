import os
from werkzeug.security import generate_password_hash

class Config:
    # Core
    SECRET_KEY = os.environ.get('SECRET_KEY', 'change-this-in-production')
    SQLALCHEMY_DATABASE_URI = os.environ.get(
        'DATABASE_URL',
        'sqlite:////opt/digishakti/safehouse/safehouse.db'
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False

    # Maximum upload/request size: 20 MB
    MAX_CONTENT_LENGTH = 20 * 1024 * 1024

    # Session security
    SESSION_COOKIE_SECURE = True
    SESSION_COOKIE_HTTPONLY = True
    SESSION_COOKIE_SAMESITE = 'Lax'

    # Admin credentials
    ADMIN_USERNAME = os.environ.get('ADMIN_USERNAME', 'scrappy')
    ADMIN_PASSWORD = os.environ.get('ADMIN_PASSWORD', 'change-this-password')

    # VAPID keys for Web Push (generate with: python3 -c "from py_vapid import Vapid; v=Vapid(); v.generate_keys(); print(v.private_key, v.public_key)")
    VAPID_PRIVATE_KEY = os.environ.get('VAPID_PRIVATE_KEY', '')
    VAPID_PUBLIC_KEY = os.environ.get('VAPID_PUBLIC_KEY', '')
    VAPID_CLAIMS_EMAIL = os.environ.get('VAPID_CLAIMS_EMAIL', 'admin@dsvmstest.in')

    # Anthropic
    ANTHROPIC_API_KEY = os.environ.get('ANTHROPIC_API_KEY', '')
