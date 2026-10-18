"""Optional production serving and constrained, disposable public preview.

The regular localhost application retains its existing functionality.
"""
import os
import threading
import time
from collections import deque
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import select
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
_writes = deque()
_lock = threading.Lock()


def public_preview():
    return os.getenv('PUBLIC_DEMO', 'false').strip().lower() == 'true'


def validate_public_database(engine, db, Document):
    if not public_preview():
        return
    url = make_url(str(engine.url))
    if (os.getenv('AI_PROVIDER', 'mock').strip().lower() != 'mock'
            or os.getenv('NEBIUS_INFERENCE_ENABLED', 'false').strip().lower() == 'true'):
        raise RuntimeError('PUBLIC_DEMO requires MOCK with NEBIUS_INFERENCE_ENABLED=false.')
    if url.get_backend_name() != 'sqlite' or not url.database or url.database == ':memory:':
        raise RuntimeError('PUBLIC_DEMO requires an explicitly configured separate SQLite file.')
    primary = (ROOT / 'backend' / 'studyforge.db').resolve()
    if Path(url.database).resolve() == primary or not os.getenv('DATABASE_URL'):
        raise RuntimeError('PUBLIC_DEMO must use a separate disposable database, never the local study database.')
    if db.scalar(select(Document.id).where(Document.demo == False)) is not None:
        raise RuntimeError('PUBLIC_DEMO refused a database containing uploaded documents. Use a new disposable file; existing data was not deleted.')


async def preview_guard(request: Request, call_next):
    if public_preview() and request.url.path.startswith('/api/'):
        path = request.url.path.rstrip('/')
        blocked = (request.method == 'POST' and
                   (path == '/api/documents' or path == '/api/demo/reset' or path.endswith('/ai/prepare')))
        if blocked:
            return JSONResponse({'detail': 'Public sample preview: uploads, progress reset, and AI inference are disabled. Use the local application for your own notes.'}, status_code=403)
        if request.method != 'GET':
            # A small, global per-process guard bounds anonymous write bursts.
            # This is not authentication or a distributed abuse-defense service.
            with _lock:
                now = time.monotonic()
                while _writes and _writes[0] <= now - 60:
                    _writes.popleft()
                if len(_writes) >= 30:
                    return JSONResponse({'detail': 'Public preview is busy. Try again in one minute.'}, status_code=429, headers={'Retry-After': '60'})
                _writes.append(now)
    response = await call_next(request)
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['Referrer-Policy'] = 'no-referrer'
    if request.url.path.startswith('/api/'):
        response.headers['Cache-Control'] = 'no-store'
    return response


def install_frontend(app, directory=None):
    directory = directory or os.getenv('FRONTEND_DIST')
    if not directory:
        return  # Existing Vite development workflow is unchanged.
    root = Path(directory).resolve()
    if not (root / 'index.html').is_file():
        raise RuntimeError('FRONTEND_DIST has no production index.html. Build the frontend before starting this server.')

    @app.get('/{path:path}', include_in_schema=False)
    def frontend(path: str):
        if path == 'api' or path.startswith('api/') or path.startswith('.'):
            raise HTTPException(404, 'Not found')
        target = (root / path).resolve()
        if not target.is_relative_to(root) or any(part.startswith('.') for part in Path(path).parts):
            raise HTTPException(404, 'Not found')
        if target.is_file():
            return FileResponse(target)
        # Missing assets must stay 404, not return HTML disguised as JavaScript.
        if path.startswith('assets/') or Path(path).suffix:
            raise HTTPException(404, 'Not found')
        return FileResponse(root / 'index.html', headers={'Cache-Control': 'no-cache'})
