import uuid
import re
from datetime import datetime
from src.database import get_db
from src.utils.auth import hash_password

def get_users(req):
    user = req.require_auth('admin', 'counselor')
    if not user: return
    conn = get_db()
    users = conn.execute("SELECT id, name, email, role, created_at FROM users ORDER BY name").fetchall()
    conn.close()
    req.send_json([dict(u) for u in users])

def create_user(req, body):
    user = req.require_auth('admin')
    if not user: return
    name = str(body.get('name', '')).strip()
    email = str(body.get('email', '')).strip().lower()
    password = str(body.get('password', ''))
    role = body.get('role')
    if not name or len(name) > 100:
        return req.send_error_json("A valid name is required")
    if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
        return req.send_error_json("A valid email is required")
    if len(password) < 12 or not re.search(r'[A-Z]', password) or not re.search(r'[a-z]', password) or not re.search(r'\d', password):
        return req.send_error_json("Password must be 12+ characters and include uppercase, lowercase, and a number")
    if role not in ('admin', 'telecaller', 'counselor', 'accountant'):
        return req.send_error_json("Invalid role")
    conn = get_db()
    uid = str(uuid.uuid4())
    try:
        conn.execute(
            "INSERT INTO users VALUES (?,?,?,?,?,?)",
            (uid, name, email, hash_password(password), role, datetime.utcnow().isoformat())
        )
        conn.commit()
    except Exception as e:
        conn.close()
        message = "Email already exists" if "UNIQUE" in str(e) else "Unable to create user"
        return req.send_error_json(message)
    conn.close()
    req.send_json({'id': uid, 'message': 'User created'}, 201)
