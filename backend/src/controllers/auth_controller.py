from src.database import get_db
from src.utils.auth import verify_password, create_token
import time

_FAILED_LOGINS = {}
_LOCKOUT_SECONDS = 15 * 60
_MAX_ATTEMPTS = 5

def _login_is_locked(email):
    failed = _FAILED_LOGINS.get(email)
    return bool(failed and failed['count'] >= _MAX_ATTEMPTS and failed['until'] > time.time())

def _record_failed_login(email):
    failed = _FAILED_LOGINS.setdefault(email, {'count': 0, 'until': 0})
    failed['count'] += 1
    if failed['count'] >= _MAX_ATTEMPTS:
        failed['until'] = time.time() + _LOCKOUT_SECONDS

def auth_login(req, body):
    email = str(body.get('email', '')).strip().lower()
    password = body.get('password', '')
    if _login_is_locked(email):
        return req.send_error_json('Too many failed login attempts. Try again later.', 429)
    conn = get_db()
    user = conn.execute("SELECT * FROM users WHERE email=?", (email,)).fetchone()
    conn.close()
    if not user or not verify_password(password, user['password_hash']):
        _record_failed_login(email)
        return req.send_error_json('Invalid credentials', 401)
    _FAILED_LOGINS.pop(email, None)
    token = create_token(user['id'], user['role'])
    req.send_json({
        'token': token,
        'user': {'id': user['id'], 'name': user['name'], 'email': user['email'], 'role': user['role']}
    })

def auth_me(req):
    user = req.require_auth()
    if not user:
        return
    req.send_json({'id': user['id'], 'name': user['name'], 'email': user['email'], 'role': user['role']})
