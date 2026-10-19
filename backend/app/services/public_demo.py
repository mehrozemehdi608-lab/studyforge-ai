"""Expiring anonymous server-side sessions for a single-worker public demo."""
import asyncio
from collections import deque
from contextvars import ContextVar
import hashlib
from http.cookies import SimpleCookie
import os
import re
import secrets
import threading
import time
from urllib.parse import urlsplit
from fastapi import HTTPException
from sqlalchemy import delete, select, func, or_, update, cast, Text, LargeBinary
from sqlalchemy.exc import SQLAlchemyError
from starlette.requests import Request
from starlette.responses import JSONResponse
from .pdf_core import PUBLIC_MULTIPART_MAX_BYTES
from ..models import (Document, Quiz, StudyMaterial, ResourceCache, VisitorRecord,
                      VisitorSession, SessionLocal, DemoBudget, AccountRecord)
from ..auth_config import enabled as authenticated_mode

current_visitor = ContextVar('studyforge_visitor', default=None)
TTL = 3600
MAX_SESSIONS = 200
MAX_DOCUMENTS = 100
MAX_QUIZZES = 1000
MAX_DB_BYTES = 32 * 1024**2
_lock = threading.RLock()
_active = threading.BoundedSemaphore(8)
_writes = deque()


def transaction_limits(db):
    if public() and db.bind.dialect.name == 'postgresql':
        db.connection().exec_driver_sql("SET LOCAL statement_timeout = '5s'")
        db.connection().exec_driver_sql("SET LOCAL lock_timeout = '1500ms'")


def public():
    return authenticated_mode() or os.getenv('PUBLIC_DEMO', 'false').strip().lower() == 'true'


def ids(db, kind):
    if authenticated_mode():
        user_id = db.info.get('user_id')
        if not user_id:
            raise HTTPException(401, 'Please sign in to continue.')
        return select(AccountRecord.record_id).where(AccountRecord.kind == kind, AccountRecord.user_id == user_id)
    owner = db.info.get('visitor')
    if public() and not owner:
        raise HTTPException(401, 'Visitor session unavailable. Reload this page.')
    return select(VisitorRecord.record_id).where(VisitorRecord.kind == kind, VisitorRecord.owner == owner)


def documents_query(db):
    query = select(Document)
    return query.where(or_(Document.demo == True, Document.id.in_(ids(db, 'document')))) if public() else query


def quizzes_query(db):
    query = select(Quiz)
    return query.where(Quiz.id.in_(ids(db, 'quiz'))) if public() else query


def register(db, kind, row):
    if public():
        if authenticated_mode():
            user_id = db.info.get('user_id')
            if not user_id: raise HTTPException(401, 'Please sign in to continue.')
            db.flush()
            db.add(AccountRecord(kind=kind, record_id=row.id, user_id=user_id))
            db.flush()
            if storage_bytes(db) > 24 * 1024**2:
                raise HTTPException(507, 'Workspace storage is full. Please contact the project owner.')
            return
        owner = db.info.get('visitor')
        if not owner: raise HTTPException(401, 'Visitor session unavailable. Reload this page.')
        db.flush()
        db.add(VisitorRecord(kind=kind, record_id=row.id, owner=owner))
        db.flush()
        if storage_bytes(db) > 24 * 1024**2:
            raise HTTPException(507, 'Temporary demo storage is full. Please return after sessions expire.')


def storage_bytes(db):
    """Logical data budget; provider allocation/dead-row overhead is separate."""
    total = 0
    for model, fields in ((Document, (Document.title, Document.text, Document.pages)),
                          (Quiz, (Quiz.questions, Quiz.result)),
                          (ResourceCache, (ResourceCache.payload,))):
        sizes = []
        for field in fields:
            value = cast(field, Text)
            sizes.append(func.octet_length(value) if db.bind.dialect.name == 'postgresql'
                         else func.length(cast(value, LargeBinary)))
        for size in sizes:
            total += db.scalar(select(func.coalesce(func.sum(size), 0)).select_from(model))
    return total


def take_write_lease():
    """Atomic database lease/rate budget, shared across serverless instances."""
    token, now = secrets.token_hex(16), time.time()
    with SessionLocal() as db:
        transaction_limits(db)
        # Outlast Vercel's configured 60-second ceiling if an instance is killed.
        changed = db.execute(update(DemoBudget).where(DemoBudget.id == 1, DemoBudget.lease_until <= now)
                             .values(lease_until=now + 75, lease_owner=token))
        if changed.rowcount != 1:
            raise HTTPException(503, 'The demo is processing another request. Retry shortly.')
        budget = db.get(DemoBudget, 1)
        window = int(now // 60)
        if budget.window != window: budget.window, budget.hits = window, 0
        if budget.hits >= 30:
            raise HTTPException(429, 'Public demo request limit reached. Retry in one minute.')
        budget.hits += 1
        db.commit()
    return token


def release_write_lease(token):
    with SessionLocal() as db:
        transaction_limits(db)
        db.execute(update(DemoBudget).where(DemoBudget.id == 1, DemoBudget.lease_owner == token)
                   .values(lease_until=0, lease_owner=''))
        db.commit()


def capacity(db, kind):
    if not public(): return
    model, maximum, personal = (Document, MAX_DOCUMENTS, 3) if kind == 'document' else (Quiz, MAX_QUIZZES, 50)
    count = db.scalar(select(func.count()).select_from(model))
    own = db.scalar(select(func.count()).select_from(AccountRecord).where(
        AccountRecord.kind == kind, AccountRecord.user_id == db.info.get('user_id'))) if authenticated_mode() else db.scalar(
        select(func.count()).select_from(VisitorRecord).where(
        VisitorRecord.kind == kind, VisitorRecord.owner == db.info.get('visitor')))
    if count >= maximum or own >= personal:
        if authenticated_mode():
            raise HTTPException(429, 'Workspace capacity reached (3 uploads and 50 quiz records per account). Use the sample notes or contact the project owner.')
        raise HTTPException(429, 'Temporary demo capacity reached. Use the sample notes or return after this session expires.')


def cleanup(db, now=None, commit=True):
    if not public(): return
    now = time.time() if now is None else now
    if authenticated_mode():
        # Preserve legacy anonymous records during the opt-in migration. Account
        # documents are independent of login-session lifetime, never TTL-deleted.
        from .auth import expire_credentials
        expire_credentials(db, now)
        db.execute(delete(ResourceCache).where(ResourceCache.expires_at <= now))
        keep = select(ResourceCache.key).order_by(ResourceCache.fetched_at.desc()).limit(100)
        db.execute(delete(ResourceCache).where(ResourceCache.key.not_in(keep)))
        if commit: db.commit()
        return
    active = select(VisitorSession.token_hash).where(VisitorSession.expires_at > now)
    records = db.scalars(select(VisitorRecord).where(VisitorRecord.owner.not_in(active))).all()
    doc_ids = [r.record_id for r in records if r.kind == 'document']
    quiz_ids = [r.record_id for r in records if r.kind == 'quiz']
    if quiz_ids: db.execute(delete(Quiz).where(Quiz.id.in_(quiz_ids)))
    if doc_ids:
        db.execute(delete(StudyMaterial).where(StudyMaterial.document_id.in_(doc_ids)))
        db.execute(delete(Document).where(Document.id.in_(doc_ids), Document.demo == False))
    db.execute(delete(VisitorRecord).where(VisitorRecord.owner.not_in(active)))
    db.execute(delete(VisitorSession).where(VisitorSession.expires_at <= now))
    db.execute(delete(ResourceCache).where(ResourceCache.expires_at <= now))
    keep = select(ResourceCache.key).order_by(ResourceCache.fetched_at.desc()).limit(100)
    db.execute(delete(ResourceCache).where(ResourceCache.key.not_in(keep)))
    if commit: db.commit()


def configure_storage(db):
    if not public(): return
    if db.bind.dialect.name != 'sqlite': return
    page_size = db.connection().exec_driver_sql('PRAGMA page_size').scalar()
    pages = db.connection().exec_driver_sql('PRAGMA page_count').scalar()
    if pages * page_size > MAX_DB_BYTES:
        raise RuntimeError('Disposable database exceeds its storage budget. Select a new temporary database; no data was deleted.')
    db.connection().exec_driver_sql(f'PRAGMA max_page_count={MAX_DB_BYTES // page_size}')
    db.commit()


def resolve_session(cookie, now=None):
    now = time.time() if now is None else now
    secure = os.getenv('PUBLIC_COOKIE_SECURE', 'true').lower() != 'false'
    name = '__Host-studyforge' if secure else 'studyforge-local-demo'
    parsed = SimpleCookie()
    try: parsed.load(cookie)
    except Exception: pass
    value = parsed[name].value if name in parsed else ''
    digest = hashlib.sha256(value.encode()).hexdigest() if re.fullmatch(r'[A-Za-z0-9_-]{43}', value) else ''
    with _lock, SessionLocal() as db:
        transaction_limits(db)
        if db.bind.dialect.name == 'postgresql':
            db.connection().exec_driver_sql('SELECT pg_advisory_xact_lock(739401)')
        cleanup(db, now, commit=False)
        session = db.get(VisitorSession, digest) if digest else None
        if session:
            owner = session.token_hash
            db.commit()
            return owner, None
        if db.scalar(select(func.count()).select_from(VisitorSession)) >= MAX_SESSIONS:
            raise HTTPException(503, 'The temporary demo is full. Please return later.')
        value = secrets.token_urlsafe(32)
        digest = hashlib.sha256(value.encode()).hexdigest()
        db.add(VisitorSession(token_hash=digest, expires_at=now + TTL)); db.commit()
    cookie = SimpleCookie(); cookie[name] = value
    cookie[name]['path'] = '/'; cookie[name]['httponly'] = True
    cookie[name]['samesite'] = 'Strict'; cookie[name]['max-age'] = TTL
    if secure: cookie[name]['secure'] = True
    return digest, cookie.output(header='').strip()


class PublicDemoMiddleware:
    def __init__(self, app): self.app = app

    async def __call__(self, scope, receive, send):
        if scope['type'] != 'http' or not public():
            return await self.app(scope, receive, send)
        request = Request(scope)
        path, method = scope['path'], scope['method']
        if path == '/api/health' or path.startswith('/assets/') or path.startswith('/api/auth/'):
            return await self.app(scope, receive, send)
        async def error(status, detail):
            await JSONResponse({'detail': detail}, status_code=status,
                headers={'Cache-Control':'no-store','X-Content-Type-Options':'nosniff','Referrer-Policy':'no-referrer', **({'Retry-After':'60'} if status == 429 else {})})(scope, receive, send)
        if not _active.acquire(blocking=False):
            return await error(503, 'The demo is busy. Please retry shortly.')
        lease = None; context = None; started = False
        try:
            if method not in ('GET', 'HEAD'):
                if request.headers.get('sec-fetch-site') == 'cross-site':
                    return await error(403, 'Cross-site changes are not allowed.')
                origin = request.headers.get('origin')
                if origin and urlsplit(origin).netloc != request.headers.get('host'):
                    return await error(403, 'Cross-site changes are not allowed.')
                if path.rstrip('/').endswith('/ai/prepare'):
                    return await error(403, 'Real AI inference is disabled in this public MOCK demo.')
                lease = await asyncio.to_thread(take_write_lease)
                limit = PUBLIC_MULTIPART_MAX_BYTES if path.rstrip('/') == '/api/documents' else 32768
                body = bytearray()
                try:
                    async with asyncio.timeout(15):
                        while True:
                            message = await receive()
                            if message['type'] == 'http.disconnect': return
                            chunk = message.get('body', b'')
                            if len(body) + len(chunk) > limit:
                                return await error(413, 'Request exceeds the public demo upload or form limit.')
                            body.extend(chunk)
                            if not message.get('more_body'): break
                except TimeoutError:
                    return await error(408, 'Upload timed out. Try a smaller file.')
                consumed = False
                original_receive = receive
                async def bounded_receive():
                    nonlocal consumed
                    if not consumed:
                        consumed = True
                        return {'type':'http.request','body':bytes(body),'more_body':False}
                    return await original_receive()
                receive = bounded_receive
            cookie = None
            if not authenticated_mode():
                owner, cookie = await asyncio.to_thread(resolve_session, request.headers.get('cookie', ''))
                context = current_visitor.set(owner)
            async def response(message):
                nonlocal started
                if message['type'] == 'http.response.start':
                    started = True
                    message.setdefault('headers', []).extend([
                        (b'cache-control',b'no-store'), (b'x-content-type-options',b'nosniff'),
                        (b'referrer-policy',b'no-referrer')])
                    if cookie: message['headers'].append((b'set-cookie', cookie.encode('latin-1')))
                await send(message)
            async with asyncio.timeout(35):
                await self.app(scope, receive, response)
        except TimeoutError:
            if started: raise
            await error(408, 'The demo request timed out. Retry shortly.')
        except HTTPException as exc:
            if started: raise
            await error(exc.status_code, exc.detail)
        except (SQLAlchemyError, MemoryError, OSError):
            if started: raise
            await error(503, 'Temporary storage or processing capacity is unavailable. Please retry later.')
        finally:
            if context is not None: current_visitor.reset(context)
            if lease:
                try: await asyncio.to_thread(release_write_lease, lease)
                except SQLAlchemyError: pass  # Lease expires even if the DB is unavailable.
            _active.release()
