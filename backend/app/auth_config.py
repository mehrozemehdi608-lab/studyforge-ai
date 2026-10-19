"""Authentication is opt-in; never infer enablement from a supplied secret."""
import os
from urllib.parse import urlsplit


def enabled():
    return os.getenv('AUTH_MODE', 'disabled').strip().lower() != 'disabled'


def configuration():
    if os.getenv('AUTH_MODE', 'disabled').strip().lower() != 'google':
        raise ValueError('Google sign-in is not configured.')
    origin = os.getenv('AUTH_APP_ORIGIN', '').rstrip('/')
    url = urlsplit(origin)
    if (url.scheme not in ('https', 'http') or not url.netloc or url.username or url.password
            or url.path or url.query or url.fragment
            or (url.scheme == 'http' and (url.hostname not in ('localhost', '127.0.0.1') or os.getenv('VERCEL')))):
        raise ValueError('Configure a trusted HTTPS application origin (HTTP is allowed only on localhost).')
    client_id = os.getenv('GOOGLE_CLIENT_ID', '').strip()
    secret = os.getenv('GOOGLE_CLIENT_SECRET', '').strip()
    try:
        days = int(os.getenv('AUTH_SESSION_DAYS', '7'))
    except ValueError:
        raise ValueError('Configure a login lifetime between 1 and 30 days.') from None
    if not 1 <= days <= 30 or not client_id or not secret:
        raise ValueError('Google sign-in requires server-side configuration.')
    return dict(origin=origin, client_id=client_id, client_secret=secret,
                redirect_uri=origin + '/api/auth/google/callback', lifetime=days * 86400,
                secure=url.scheme == 'https')


def cookie_name(kind, secure):
    return ('__Host-studyforge-' if secure else 'studyforge-local-') + kind
