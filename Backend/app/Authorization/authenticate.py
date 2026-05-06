import os
from functools import wraps
import jwt
import datetime
from flask import request, jsonify

# Set the secret key used to encode and decode the JWT token
SECRET_KEY = os.environ['SECRET_KEY']


def decode_auth_token():
    """
    Decode bearer token from Authorization header.
    """
    auth_header = request.headers.get('Authorization')
    if not auth_header:
        return None, ('Authorization required', 401)

    parts = auth_header.split(' ')
    if len(parts) != 2 or parts[0].lower() != 'bearer':
        return None, ('Invalid authorization header', 401)

    try:
        decoded = jwt.decode(parts[1], os.environ['SECRET_KEY'], algorithms=["HS256"])
    except Exception:
        return None, ('Invalid token', 401)

    if decoded['exp'] < datetime.datetime.utcnow().timestamp():
        return None, ('Token expired', 401)

    return decoded, None


def require_auth(func):
    """
    Decorator to require a valid JWT token in the request header
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        decoded, error = decode_auth_token()
        if error:
            return jsonify({'message': error[0]}), error[1]

        request.token_payload = decoded
        return func(*args, **kwargs)
    return wrapper


def require_roles(*roles):
    """
    Require an authenticated token with one of the allowed roles.
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            decoded, error = decode_auth_token()
            if error:
                return jsonify({'message': error[0]}), error[1]

            if decoded.get('role') not in roles:
                return jsonify({'message': 'Forbidden'}), 403

            request.token_payload = decoded
            return func(*args, **kwargs)
        return wrapper
    return decorator
