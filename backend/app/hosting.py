"""Optional production serving and constrained, disposable public preview.

The regular localhost application retains its existing functionality.
"""
import os
from pathlib import Path

from fastapi import HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from sqlalchemy import select
from sqlalchemy.engine import make_url

ROOT = Path(__file__).resolve().parents[2]
from .services.public_demo import _writes


def public_preview():
    from .services.public_demo import public
    return public()


def validate_public_database(engine, db, Document):
    if not public_preview():
        return
    url = make_url(str(engine.url))
    if (os.getenv('AI_PROVIDER', 'mock').strip().lower() != 'mock'
            or os.getenv('NEBIUS_INFERENCE_ENABLED', 'false').strip().lower() == 'true'):
        raise RuntimeError('PUBLIC_DEMO requires MOCK with NEBIUS_INFERENCE_ENABLED=false.')
    if url.get_backend_name() == 'postgresql':
        if os.getenv('PUBLIC_DATABASE_ISOLATED', '').lower() != 'true':
            raise RuntimeError('Confirm a dedicated empty public-demo database with PUBLIC_DATABASE_ISOLATED=true; never use personal study storage.')
        if os.getenv('VERCEL') and url.query.get('sslmode') not in ('require', 'verify-ca', 'verify-full'):
            raise RuntimeError('Vercel public PostgreSQL requires TLS: configure sslmode=require or stronger.')
    elif url.get_backend_name() != 'sqlite' or not url.database or url.database == ':memory:':
        raise RuntimeError('PUBLIC_DEMO requires a separate SQLite file or dedicated PostgreSQL database.')
    primary = (ROOT / 'backend' / 'studyforge.db').resolve()
    if (url.get_backend_name() == 'sqlite' and Path(url.database).resolve() == primary) or not os.getenv('DATABASE_URL'):
        raise RuntimeError('PUBLIC_DEMO must use a separate disposable database, never the local study database.')
    from .models import VisitorRecord, Quiz, AccountRecord
    owners = select(VisitorRecord.record_id).where(VisitorRecord.kind == 'document').union(
        select(AccountRecord.record_id).where(AccountRecord.kind == 'document'))
    if db.scalar(select(Document.id).where(Document.demo == False, Document.id.not_in(owners))) is not None:
        raise RuntimeError('PUBLIC_DEMO refused unowned uploaded documents. Use a new disposable file; existing data was not deleted.')
    quiz_owners = select(VisitorRecord.record_id).where(VisitorRecord.kind == 'quiz').union(
        select(AccountRecord.record_id).where(AccountRecord.kind == 'quiz'))
    if db.scalar(select(Quiz.id).where(Quiz.id.not_in(quiz_owners))) is not None:
        raise RuntimeError('PUBLIC_DEMO refused existing private quiz history. Use a new disposable file; existing data was not deleted.')


async def preview_guard(request: Request, call_next):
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
