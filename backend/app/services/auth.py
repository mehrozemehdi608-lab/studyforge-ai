"""Google OIDC authorization code + PKCE, with opaque database-backed sessions.

Google tokens are verified and discarded. Cookies contain random tokens only;
the database stores their SHA-256 digests. No client-supplied profile is trusted.
"""
import asyncio
import base64
from contextvars import ContextVar
from datetime import datetime, timezone
import hashlib
from http.cookies import SimpleCookie, CookieError
import math
import re
import secrets
import threading
import time
from urllib.parse import urlsplit

import httpx
from httpx import AsyncClient as HttpClient
from authlib.integrations.httpx_client import AsyncOAuth2Client
from fastapi import HTTPException
from joserfc import jwt
from joserfc.jwk import KeySet
from sqlalchemy import delete, func, select
from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import Request
from starlette.responses import JSONResponse

from ..auth_config import configuration, cookie_name, enabled
from ..models import AccountUser, LoginSession, OAuthFlow, SessionLocal, DemoBudget

AUTHORIZATION_URL = 'https://accounts.google.com/o/oauth2/v2/auth'
TOKEN_URL = 'https://oauth2.googleapis.com/token'
JWKS_URL = 'https://www.googleapis.com/oauth2/v3/certs'
current_identity = ContextVar('studyforge_identity', default=None)
_lock = threading.RLock()
_admission = threading.BoundedSemaphore(8)
_jwks = None
_jwks_until = 0


def digest(value):
    return hashlib.sha256(value.encode()).hexdigest()


def token_cookie(header, kind, config):
    cookies = SimpleCookie()
    try:
        cookies.load(header)
        value = cookies[cookie_name(kind, config['secure'])].value
        return value if re.fullmatch(r'[A-Za-z0-9_-]{43}', value) else ''
    except (KeyError, ValueError, CookieError):
        return ''


def set_cookie(response, kind, value, config, lifetime):
    response.set_cookie(cookie_name(kind, config['secure']), value, max_age=lifetime,
                        secure=config['secure'], httponly=True, samesite='lax', path='/')


def auth_transaction(db):
    from .public_demo import transaction_limits
    transaction_limits(db)
    if db.bind.dialect.name == 'postgresql':
        db.connection().exec_driver_sql('SELECT pg_advisory_xact_lock(739402)')


def expire_credentials(db, now=None):
    now = time.time() if now is None else now
    db.execute(delete(LoginSession).where(LoginSession.expires_at <= now))
    db.execute(delete(OAuthFlow).where(OAuthFlow.expires_at <= now))


def start_flow():
    state, browser, nonce, verifier = (secrets.token_urlsafe(32) for _ in range(4))
    with _lock, SessionLocal() as db:
        auth_transaction(db)
        expire_credentials(db)
        # Separate shared sign-in budget; uploads keep their existing lease/rate
        # controls. This row is serialized by the auth transaction lock above.
        budget = db.get(DemoBudget, 2)
        if not budget:
            budget = DemoBudget(id=2, window=0, hits=0)
            db.add(budget)
        window = int(time.time() // 60)
        if budget.window != window:
            budget.window, budget.hits = window, 0
        if budget.hits >= 30:
            raise HTTPException(429, 'Sign-in request limit reached. Please retry in a minute.')
        budget.hits += 1
        if db.scalar(select(func.count()).select_from(OAuthFlow)) >= 200:
            raise HTTPException(429, 'Sign-in is busy. Please retry in a few minutes.')
        db.add(OAuthFlow(state_hash=digest(state), browser_hash=digest(browser), nonce=nonce,
                         verifier=verifier, expires_at=time.time() + 600))
        db.commit()
    return state, browser, nonce, verifier


def consume_flow(state, browser):
    if not re.fullmatch(r'[A-Za-z0-9_-]{43}', state) or not browser:
        raise HTTPException(400, 'Sign-in could not be verified. Start again.')
    with _lock, SessionLocal() as db:
        auth_transaction(db)
        # DELETE RETURNING makes the state single-use across serverless instances.
        row = db.execute(delete(OAuthFlow).where(
            OAuthFlow.state_hash == digest(state), OAuthFlow.browser_hash == digest(browser),
            OAuthFlow.expires_at > time.time()).returning(OAuthFlow.nonce, OAuthFlow.verifier)).first()
        db.commit()
    if not row:
        raise HTTPException(400, 'Sign-in expired or was already used. Start again.')
    return row.nonce, row.verifier


def oauth_client(config, **kwargs):
    return AsyncOAuth2Client(config['client_id'], config['client_secret'],
        redirect_uri=config['redirect_uri'], scope='openid email profile',
        code_challenge_method='S256', token_endpoint_auth_method='client_secret_post',
        timeout=httpx.Timeout(8, connect=3), follow_redirects=False, trust_env=False, **kwargs)


async def exchange_identity(code, verifier, nonce, config):
    global _jwks, _jwks_until
    async with oauth_client(config) as client:
        token = await client.fetch_token(TOKEN_URL, code=code, code_verifier=verifier)
        raw = token.get('id_token')
        if not isinstance(raw, str) or len(raw) > 16384:
            raise ValueError('Missing identity token')
        # Use only Google's published JWKS endpoint, never a token-supplied URL.
        if _jwks is None or time.time() >= _jwks_until:
            async with HttpClient(timeout=httpx.Timeout(8, connect=3), follow_redirects=False, trust_env=False) as http:
                async with http.stream('GET', JWKS_URL) as response:
                    response.raise_for_status()
                    data = bytearray()
                    async for chunk in response.aiter_bytes():
                        if len(data) + len(chunk) > 65536:
                            raise ValueError('Invalid signing keys')
                        data.extend(chunk)
                    import json
                    keys = json.loads(data)
            if not isinstance(keys, dict) or not isinstance(keys.get('keys'), list) or not 1 <= len(keys['keys']) <= 20:
                raise ValueError('Invalid signing keys')
            _jwks = KeySet.import_key_set(keys)
            _jwks_until = time.time() + 300
        identity = jwt.decode(raw, _jwks, algorithms=['RS256'])
        claims = identity.claims
        # Reject type confusion before claim validators (including array issuers).
        for field in ('iss', 'sub', 'nonce', 'email'):
            if not isinstance(claims.get(field), str) or not claims[field]:
                raise ValueError('Invalid identity claims')
        for field in ('exp', 'iat'):
            value = claims.get(field)
            if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                raise ValueError('Invalid identity lifetime')
        aud = claims.get('aud')
        if not (isinstance(aud, str) or isinstance(aud, list) and aud and all(isinstance(x, str) for x in aud)):
            raise ValueError('Invalid audience')
        jwt.JWTClaimsRegistry(leeway=30,
            iss={'essential': True, 'values': ['https://accounts.google.com', 'accounts.google.com']},
            aud={'essential': True, 'value': config['client_id']},
            exp={'essential': True}, iat={'essential': True}).validate(claims)
        if claims['iat'] > time.time() + 30 or claims['exp'] <= claims['iat']:
            raise ValueError('Invalid token time')
        if ((isinstance(aud, list) and len(aud) > 1 or 'azp' in claims)
                and claims.get('azp') != config['client_id']):
            raise ValueError('Invalid authorized party')
        if not secrets.compare_digest(claims['nonce'], nonce) or claims.get('email_verified') is not True:
            raise ValueError('Unverified identity')
        if len(claims['sub']) > 255 or len(claims['email']) > 320:
            raise ValueError('Invalid profile')
        if 'at_hash' in claims:
            access = token.get('access_token')
            if not isinstance(access, str):
                raise ValueError('Invalid access token binding')
            expected = base64.urlsafe_b64encode(hashlib.sha256(access.encode()).digest()[:16]).rstrip(b'=').decode()
            if not isinstance(claims['at_hash'], str) or not secrets.compare_digest(expected, claims['at_hash']):
                raise ValueError('Invalid access token binding')
        return claims


def safe_picture(value):
    if not isinstance(value, str) or len(value) > 1024:
        return None
    try:
        url = urlsplit(value)
    except ValueError:
        return None
    if (url.scheme == 'https' and url.hostname and not url.username and not url.password
            and (url.hostname == 'googleusercontent.com' or url.hostname.endswith('.googleusercontent.com'))):
        return value
    return None


def profile(user):
    return dict(id=user.id, display_name=user.display_name, email=user.email, picture_url=user.picture_url)


def create_login(claims, old_token, config):
    value = secrets.token_urlsafe(32)
    with _lock, SessionLocal() as db:
        auth_transaction(db)
        expire_credentials(db)
        user = db.scalar(select(AccountUser).where(AccountUser.google_sub == claims['sub']))
        if not user:
            if db.scalar(select(func.count()).select_from(AccountUser)) >= 200:
                raise HTTPException(503, 'This demonstration has reached its account capacity.')
            user = AccountUser(id=secrets.token_hex(16), google_sub=claims['sub'], created_at=datetime.now(timezone.utc).isoformat())
            db.add(user)
        name = claims.get('name')
        user.display_name = name[:200] if isinstance(name, str) and name.strip() else 'Student'
        user.email = claims['email']
        user.picture_url = safe_picture(claims.get('picture'))
        user.last_login = datetime.now(timezone.utc).isoformat()
        db.flush()
        # Rotate the browser's old session and bound returning sessions per account.
        if old_token:
            db.execute(delete(LoginSession).where(LoginSession.token_hash == digest(old_token)))
        keep = select(LoginSession.token_hash).where(LoginSession.user_id == user.id).order_by(LoginSession.expires_at.desc()).limit(4)
        db.execute(delete(LoginSession).where(LoginSession.user_id == user.id, LoginSession.token_hash.not_in(keep)))
        if db.scalar(select(func.count()).select_from(LoginSession)) >= 200:
            raise HTTPException(503, 'Sign-in capacity reached. Please retry later.')
        db.add(LoginSession(token_hash=digest(value), user_id=user.id, csrf_secret=secrets.token_urlsafe(32),
                            expires_at=time.time() + config['lifetime']))
        db.commit()
    return value


def resolve_login(value):
    if not value:
        return None
    with SessionLocal() as db:
        from .public_demo import transaction_limits
        transaction_limits(db)
        row = db.get(LoginSession, digest(value))
        if not row or row.expires_at <= time.time():
            return None
        user = db.get(AccountUser, row.user_id)
        return dict(user=profile(user), csrf_token=row.csrf_secret, token_hash=row.token_hash) if user else None


class AuthenticationMiddleware:
    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or not enabled():
            return await self.app(scope, receive, send)
        path = scope['path'].rstrip('/')
        # Health and static assets contain no workspace data.
        if not path.startswith('/api') and path not in ('/docs', '/redoc', '/openapi.json'):
            return await self.app(scope, receive, send)
        if path == '/api/health':
            return await self.app(scope, receive, send)
        async def error(status, message):
            await JSONResponse({'detail': message}, status_code=status,
                headers={'Cache-Control': 'no-store', 'Referrer-Policy': 'no-referrer'})(scope, receive, send)
        if not _admission.acquire(blocking=False):
            return await error(503, 'Sign-in is busy. Please retry shortly.')
        context = None
        try:
            public_paths = ('/api/auth/session', '/api/auth/google/start', '/api/auth/google/callback')
            try:
                config = configuration()
            except ValueError:
                if path in public_paths:
                    return await self.app(scope, receive, send)
                return await error(401, 'Google sign-in is not configured. Contact the project owner.')
            identity = await asyncio.to_thread(resolve_login, token_cookie(Request(scope).headers.get('cookie', ''), 'auth', config))
            if path not in public_paths and not identity:
                return await error(401, 'Please sign in to continue.')
            request = Request(scope)
            if scope['method'] not in ('GET', 'HEAD'):
                csrf = request.headers.get('x-csrf-token', '')
                if (not identity or request.headers.get('origin') != config['origin']
                        or request.headers.get('sec-fetch-site') == 'cross-site'
                        or not re.fullmatch(r'[A-Za-z0-9_-]{43}', csrf)
                        or not secrets.compare_digest(csrf, identity['csrf_token'])):
                    return await error(403, 'Your session could not verify this change. Refresh and try again.')
            context = current_identity.set(identity)
            await self.app(scope, receive, send)
        except (SQLAlchemyError, OSError, MemoryError):
            await error(503, 'Sign-in storage is temporarily unavailable. Please retry later.')
        finally:
            if context is not None:
                current_identity.reset(context)
            _admission.release()
