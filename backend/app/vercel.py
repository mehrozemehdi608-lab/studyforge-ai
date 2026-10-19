"""Vercel's native FastAPI entrypoint. No SQLite fallback or personal files."""
import os
from pathlib import Path
from fastapi import HTTPException
from starlette.responses import JSONResponse

if os.getenv('VERCEL'):
    if (os.getenv('PUBLIC_DEMO', '').lower() != 'true'
            or os.getenv('AI_PROVIDER', 'mock').lower() != 'mock'
            or os.getenv('NEBIUS_INFERENCE_ENABLED', 'false').lower() != 'false'
            or os.getenv('PUBLIC_COOKIE_SECURE', 'true').lower() != 'true'):
        raise RuntimeError('Vercel requires PUBLIC_DEMO=true, MOCK, inference disabled, and secure visitor cookies.')
    if not os.getenv('DATABASE_URL', '').startswith(('postgresql://', 'postgresql+psycopg://', 'postgres://')):
        raise RuntimeError('Vercel requires a dedicated shared PostgreSQL DATABASE_URL. SQLite scratch storage is not reliable.')

# Vercel's frontend integration replaces only production file serving;
# backend/app/main.py remains the normal local development entrypoint.
os.environ.pop('FRONTEND_DIST', None)
from .main import app

build = Path(__file__).resolve().parents[2] / 'frontend' / 'dist'

class StaticBoundary:
    """Match CDN navigation semantics when rehearsing the native app locally."""
    def __init__(self, app): self.app = app
    async def __call__(self, scope, receive, send):
        if scope['type'] == 'http':
            path = scope['path'].lstrip('/')
            if not path.startswith('api/') and (Path(path).suffix or any(p.startswith('.') for p in Path(path).parts)):
                target = (build / path).resolve()
                if not target.is_relative_to(build) or not target.is_file():
                    return await JSONResponse({'detail':'Not found'},status_code=404)(scope,receive,send)
        await self.app(scope,receive,send)

app.add_middleware(StaticBoundary)

@app.api_route('/api/{missing:path}', methods=['GET', 'HEAD', 'POST', 'PUT', 'PATCH', 'DELETE'], include_in_schema=False)
def unknown_api(missing: str):
    raise HTTPException(404, 'API endpoint not found')

app.frontend('/', directory=build, fallback='index.html')
