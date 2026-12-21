"""Authentication — Google OAuth 2.0 + session management + role-based access + TOTP MFA."""
import json, os, secrets, threading, urllib.request, urllib.parse
from datetime import datetime, timedelta
import pyotp
import crypto

try:
    from auth_config import (GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET, GOOGLE_REDIRECT_URI,
                              ALLOWED_DOMAIN, SESSION_HOURS)
except ImportError:
    # auth_config.py not present (Cloud Run) — read from environment variables
    GOOGLE_CLIENT_ID     = os.environ.get('GOOGLE_CLIENT_ID',     'NOT_CONFIGURED')
    GOOGLE_CLIENT_SECRET = os.environ.get('GOOGLE_CLIENT_SECRET', 'NOT_CONFIGURED')
    GOOGLE_REDIRECT_URI  = os.environ.get('GOOGLE_REDIRECT_URI',  'https://localhost:8765/auth/callback')
    ALLOWED_DOMAIN       = os.environ.get('ALLOWED_DOMAIN',       'merlindataquality.com')
    SESSION_HOURS        = int(os.environ.get('SESSION_HOURS',    '72'))

ROLE_ORDER = {'user': 0, 'admin': 1, 'superadmin': 2}

ALLOWED_USERS = {
    'fdeniard@merlindataquality.com':   'superadmin',
    'slmazares@merlindataquality.com':  'user',
    'sframarin@merlindataquality.com':  'user',
    'econcalves@merlindataquality.com': 'user',
    'pdisanti@merlindataquality.com':   'user',
}

# Derived from ALLOWED_USERS — used by server.py to protect the superadmin account
SUPERADMIN_EMAIL = next(e for e, r in ALLOWED_USERS.items() if r == 'superadmin')

# In-memory session cache: {token: session_dict}
_sessions: dict = {}
_lock = threading.Lock()

COOKIE_NAME    = 'merlin_session'
PREAUTH_COOKIE = 'merlin_preauth'
APP_NAME       = 'MerlinEERR'

# Pre-auth store: tokens issued after OAuth but before MFA verification
# {token: {'user': dict, 'expires': datetime}}
_preauth: dict = {}
_preauth_lock  = threading.Lock()


# ── Role helpers ──────────────────────────────────────────────────────────────

def has_role(user_role: str, required: str) -> bool:
    return ROLE_ORDER.get(user_role, -1) >= ROLE_ORDER.get(required, 0)

def is_configured() -> bool:
    return GOOGLE_CLIENT_ID not in ('NOT_CONFIGURED', 'YOUR_GOOGLE_CLIENT_ID.apps.googleusercontent.com')


# ── Google OAuth ──────────────────────────────────────────────────────────────

def google_auth_url(state: str) -> str:
    params = {
        'client_id':     GOOGLE_CLIENT_ID,
        'redirect_uri':  GOOGLE_REDIRECT_URI,
        'response_type': 'code',
        'scope':         'openid email profile',
        'state':         state,
        'hd':            ALLOWED_DOMAIN,
        'access_type':   'online',
        'prompt':        'select_account',
    }
    return 'https://accounts.google.com/o/oauth2/v2/auth?' + urllib.parse.urlencode(params)


def exchange_code(code: str) -> dict:
    data = urllib.parse.urlencode({
        'code':          code,
        'client_id':     GOOGLE_CLIENT_ID,
        'client_secret': GOOGLE_CLIENT_SECRET,
        'redirect_uri':  GOOGLE_REDIRECT_URI,
        'grant_type':    'authorization_code',
    }).encode()
    req = urllib.request.Request(
        'https://oauth2.googleapis.com/token', data=data,
        headers={'Content-Type': 'application/x-www-form-urlencoded'},
        method='POST',
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())


def get_google_user(access_token: str) -> dict:
    req = urllib.request.Request(
        'https://www.googleapis.com/oauth2/v3/userinfo',
        headers={'Authorization': f'Bearer {access_token}'},
    )
    with urllib.request.urlopen(req, timeout=15) as r:
        return json.loads(r.read())


# ── User DB helpers ───────────────────────────────────────────────────────────

def get_or_create_user(con, email: str, name: str, picture: str, google_sub: str) -> dict:
    """Find existing user by email, or create only if email is in ALLOWED_USERS."""
    row = con.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone()
    if row:
        if not row['is_active']:
            return None  # deactivated
        # Always sync role from ALLOWED_USERS (protects against GCS backup with stale role)
        canonical_role = ALLOWED_USERS.get(email, row['role'])
        con.execute(
            "UPDATE users SET name=?,picture=?,google_sub=?,role=?,last_login=strftime('%Y-%m-%dT%H:%M:%S','now') WHERE id=?",
            (name, picture, google_sub, canonical_role, row['id']),
        )
        con.commit()
        return dict(con.execute('SELECT * FROM users WHERE id=?', (row['id'],)).fetchone())
    # New user — only allow if email is in the whitelist
    if email not in ALLOWED_USERS:
        return None  # unauthorized
    role = ALLOWED_USERS[email]
    con.execute(
        'INSERT INTO users(email,name,picture,google_sub,role) VALUES(?,?,?,?,?)',
        (email, name, picture, google_sub, role),
    )
    con.commit()
    return dict(con.execute('SELECT * FROM users WHERE email=?', (email,)).fetchone())


# ── Pre-auth (post-OAuth, pre-MFA) ───────────────────────────────────────────

def create_preauth(user: dict) -> str:
    """Issue a short-lived pre-auth token after OAuth success, before MFA."""
    token = secrets.token_urlsafe(32)
    expires = datetime.now() + timedelta(minutes=10)
    with _preauth_lock:
        _preauth[token] = {'user': user, 'expires': expires}
    return token


def get_preauth(cookie_header: str) -> dict | None:
    """Extract and validate pre-auth token from cookie. Returns user dict or None."""
    token = _parse_cookie(cookie_header, PREAUTH_COOKIE)
    if not token:
        return None
    now = datetime.now()
    with _preauth_lock:
        entry = _preauth.get(token)
    if entry and entry['expires'] > now:
        return entry['user']
    return None


def consume_preauth(cookie_header: str) -> dict | None:
    """Get pre-auth user and remove the token (single use)."""
    token = _parse_cookie(cookie_header, PREAUTH_COOKIE)
    if not token:
        return None
    now = datetime.now()
    with _preauth_lock:
        entry = _preauth.pop(token, None)
    if entry and entry['expires'] > now:
        return entry['user']
    return None


def _parse_cookie(cookie_header: str, name: str) -> str | None:
    for part in (cookie_header or '').split(';'):
        p = part.strip()
        if p.startswith(name + '='):
            return p[len(name)+1:]
    return None


# ── TOTP / MFA ────────────────────────────────────────────────────────────────

def generate_mfa_secret() -> str:
    return pyotp.random_base32()


def get_totp_uri(secret: str, email: str) -> str:
    return pyotp.TOTP(secret).provisioning_uri(name=email, issuer_name=APP_NAME)


def verify_totp(secret: str, code: str) -> bool:
    """Verify a 6-digit TOTP code. Accepts ±1 window (30 s drift tolerance)."""
    if not secret or not code:
        return False
    plain = crypto.decrypt_field(secret)
    totp = pyotp.TOTP(plain)
    return totp.verify(code.strip(), valid_window=1)


def enable_mfa(con, user_id: int, secret: str):
    con.execute('UPDATE users SET mfa_secret=?, mfa_enabled=1 WHERE id=?',
                (crypto.encrypt_field(secret), user_id))
    con.commit()


def disable_mfa(con, user_id: int):
    con.execute('UPDATE users SET mfa_secret=NULL, mfa_enabled=0 WHERE id=?', (user_id,))
    con.commit()


# ── Session management ────────────────────────────────────────────────────────

def create_session(con, user: dict) -> tuple:
    token      = secrets.token_urlsafe(32)
    expires_at = (datetime.now() + timedelta(hours=SESSION_HOURS)).isoformat()
    con.execute('INSERT INTO sessions(token,user_id,expires_at) VALUES(?,?,?)',
                (token, user['id'], expires_at))
    con.commit()
    with _lock:
        _sessions[token] = {**user, 'expires_at': expires_at}
    # Backup DB to GCS so sessions survive redeploys
    try:
        import gcs as _gcs
        if _gcs.enabled():
            import threading as _t
            _t.Thread(target=_backup_db_to_gcs, daemon=True).start()
    except Exception:
        pass
    return token, expires_at


def _backup_db_to_gcs():
    try:
        import gcs as _gcs
        from pathlib import Path as _P
        import os as _os
        db_path = _P(__file__).parent.parent / 'datos' / 'merlin.db'
        if db_path.exists():
            _gcs.upload_file(str(db_path), 'backups/merlin-latest.db')
    except Exception:
        pass


def get_session(cookie_header: str, con=None):
    token = _parse_cookie(cookie_header, COOKIE_NAME)
    if not token:
        return None
    now = datetime.now().isoformat()
    with _lock:
        cached = dict(_sessions[token]) if token in _sessions else None
    if cached:
        return cached if cached.get('expires_at', '') > now else None
    if con:
        row = con.execute(
            '''SELECT s.token, s.expires_at, u.id, u.email, u.role,
                      u.name, u.picture, u.is_active
               FROM sessions s JOIN users u ON u.id=s.user_id
               WHERE s.token=?''', (token,)
        ).fetchone()
        if row and row['expires_at'] > now and row['is_active']:
            sess = dict(row)
            with _lock:
                _sessions[token] = sess
            return sess
    return None


def delete_session(token: str, con=None):
    with _lock:
        _sessions.pop(token, None)
    if con:
        con.execute('DELETE FROM sessions WHERE token=?', (token,))
        con.commit()


def invalidate_user_sessions(user_id: int, con):
    """Purge all sessions for a user from both in-memory cache and DB.
    Call after role change, deactivation, or deletion so changes take effect immediately.
    """
    rows = con.execute('SELECT token FROM sessions WHERE user_id=?', (user_id,)).fetchall()
    tokens = [r['token'] for r in rows]
    with _lock:
        for t in tokens:
            _sessions.pop(t, None)
    con.execute('DELETE FROM sessions WHERE user_id=?', (user_id,))
    con.commit()


def get_permissions(role: str, con) -> dict:
    """Return {resource: {view, edit}} for a role. Superadmin gets everything."""
    if role == 'superadmin':
        resources = ['pl_ar','pl_mx','pl_us','pl_holding',
                     'budget_ar','budget_mx','budget_us',
                     'tc_ipc','cons_map','admin_db','users']
        return {r: {'view': True, 'edit': True} for r in resources}
    rows = con.execute(
        'SELECT resource, can_view, can_edit FROM role_permissions WHERE role=?', (role,)
    ).fetchall()
    perms = {r['resource']: {'view': bool(r['can_view']), 'edit': bool(r['can_edit'])} for r in rows}
    perms.setdefault('users', {'view': False, 'edit': False})
    return perms


def can(role: str, resource: str, action: str, con) -> bool:
    """Check if role has permission for resource+action."""
    if role == 'superadmin':
        return True
    row = con.execute(
        'SELECT can_view, can_edit FROM role_permissions WHERE role=? AND resource=?',
        (role, resource)
    ).fetchone()
    if not row:
        return False
    return bool(row['can_view'] if action == 'view' else row['can_edit'])


def warmup(con):
    """Pre-load active sessions into memory on startup."""
    now = datetime.now().isoformat()
    rows = con.execute(
        '''SELECT s.token, s.expires_at, u.id, u.email, u.role,
                  u.name, u.picture, u.is_active
           FROM sessions s JOIN users u ON u.id=s.user_id
           WHERE s.expires_at > ? AND u.is_active=1''', (now,)
    ).fetchall()
    with _lock:
        for r in rows:
            _sessions[r['token']] = dict(r)
    print(f'[Auth] {len(rows)} sesión(es) activa(s) en caché')
