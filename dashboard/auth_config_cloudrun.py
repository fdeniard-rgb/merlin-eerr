# auth_config para Cloud Run — lee 100% de env vars, sin fallbacks hardcodeados.
# El Dockerfile lo copia como auth_config.py al momento del build.
import os as _os

GOOGLE_CLIENT_ID     = _os.environ.get('GOOGLE_CLIENT_ID',     '')
GOOGLE_CLIENT_SECRET = _os.environ.get('GOOGLE_CLIENT_SECRET', '')
GOOGLE_REDIRECT_URI  = _os.environ.get('GOOGLE_REDIRECT_URI',  '')

ALLOWED_DOMAIN   = _os.environ.get('ALLOWED_DOMAIN',   'merlindataquality.com')
SUPERADMIN_EMAIL = _os.environ.get('SUPERADMIN_EMAIL',  'fdeniard@merlindataquality.com')
SESSION_HOURS    = int(_os.environ.get('SESSION_HOURS', '8'))

SMTP_HOST     = _os.environ.get('SMTP_HOST',     'smtp.gmail.com')
SMTP_PORT     = int(_os.environ.get('SMTP_PORT', '587'))
SMTP_USER     = _os.environ.get('SMTP_USER',     'noreply@merlindataquality.com')
SMTP_PASSWORD = _os.environ.get('SMTP_PASSWORD', '')
PLATFORM_URL  = _os.environ.get('PLATFORM_URL',  'https://merlin.merlindataquality.com')
