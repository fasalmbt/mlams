import json
import os
import time
from functools import wraps
from http.server import BaseHTTPRequestHandler
from src.utils.auth import decode_token
from src.database import get_db

MAX_BODY_BYTES = int(os.environ.get('MAX_BODY_BYTES', 2 * 1024 * 1024))
ALLOWED_ORIGINS = {
    origin.strip().rstrip('/')
    for origin in os.environ.get(
        'CORS_ORIGINS',
        'http://localhost:5050,http://127.0.0.1:5050,null'
    ).split(',')
    if origin.strip()
}

class JSONHTTPRequestHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass  # Suppress default logging

    def send_json(self, data, status=200):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header('Content-Type', 'application/json')
        self.send_header('Content-Length', len(body))
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Referrer-Policy', 'no-referrer')
        self.send_header('Content-Security-Policy', "default-src 'none'; frame-ancestors 'none'")
        origin = self.headers.get('Origin')
        if origin and origin.rstrip('/') in ALLOWED_ORIGINS:
            self.send_header('Access-Control-Allow-Origin', origin)
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(body)

    def set_cors(self):
        origin = self.headers.get('Origin')
        if origin and origin.rstrip('/') in ALLOWED_ORIGINS:
            self.send_header('Access-Control-Allow-Origin', origin)
        self.send_header('Access-Control-Allow-Methods', 'GET, POST, PUT, DELETE, OPTIONS')
        self.send_header('Access-Control-Allow-Headers', 'Content-Type, Authorization')
        self.send_header('X-Content-Type-Options', 'nosniff')
        self.send_header('X-Frame-Options', 'DENY')
        self.send_header('Cache-Control', 'no-store')

    def send_error_json(self, msg, status=400):
        self.send_json({'error': msg}, status)

    def do_OPTIONS(self):
        self.send_response(200)
        self.set_cors()
        self.end_headers()

    def get_body(self):
        try:
            length = int(self.headers.get('Content-Length', 0))
        except ValueError:
            length = 0
        if length > MAX_BODY_BYTES:
            self.send_error_json('Request body too large', 413)
            return None
        ctype = self.headers.get('Content-Type', '')
        if length and 'application/json' in ctype:
            try:
                return json.loads(self.rfile.read(length))
            except json.JSONDecodeError:
                return {}
        return {}

    def get_user(self):
        auth = self.headers.get('Authorization', '')
        if not auth.startswith('Bearer '):
            return None
        token = auth[7:]
        payload = decode_token(token)
        if not payload:
            return None
        conn = get_db()
        user = conn.execute("SELECT * FROM users WHERE id=?", (payload['sub'],)).fetchone()
        conn.close()
        return dict(user) if user else None

    def require_auth(self, *roles):
        user = self.get_user()
        if not user:
            self.send_error_json('Unauthorized', 401)
            return None
        if roles and user['role'] not in roles:
            self.send_error_json('Forbidden', 403)
            return None
        return user
