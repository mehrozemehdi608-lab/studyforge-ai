"""No endpoint accepts identity claims directly from the browser."""
import asyncio
from fastapi import APIRouter, HTTPException, Request
from starlette.responses import JSONResponse, RedirectResponse
from sqlalchemy import delete
from ..auth_config import configuration, enabled
from ..models import LoginSession, SessionLocal
from ..services import auth

router = APIRouter(prefix='/api/auth', tags=['authentication'])


@router.get('/session')
def session():
    if not enabled():
        return {'mode': 'disabled', 'configured': False, 'user': None}
    try:
        configuration()
    except ValueError:
        return {'mode': 'google', 'configured': False, 'user': None}
    identity = auth.current_identity.get()
    return {'mode': 'google', 'configured': True, 'user': identity['user'] if identity else None,
            'csrf_token': identity['csrf_token'] if identity else None}


@router.get('/google/start')
async def start():
    try:
        config = configuration()
    except ValueError:
        raise HTTPException(503, 'Google sign-in is not configured. Contact the project owner.') from None
    state, browser, nonce, verifier = await asyncio.to_thread(auth.start_flow)
    async with auth.oauth_client(config) as client:
        url, _ = client.create_authorization_url(auth.AUTHORIZATION_URL, state=state,
            nonce=nonce, code_verifier=verifier, prompt='select_account')
    response = RedirectResponse(url, status_code=303)
    auth.set_cookie(response, 'login', browser, config, 600)
    response.headers['Cache-Control'] = 'no-store'
    response.headers['Referrer-Policy'] = 'no-referrer'
    return response


@router.get('/google/callback')
async def callback(request: Request):
    try:
        config = configuration()
    except ValueError:
        raise HTTPException(503, 'Google sign-in is not configured. Contact the project owner.') from None
    # Reject duplicated parameters as well as excessively large codes.
    params = request.query_params
    # Avoid putting authorization codes/state into application access logs.
    # Platform edge logs are controlled separately by the hosting provider.
    request.scope['query_string'] = b''
    if any(len(params.getlist(key)) > 1 for key in ('state', 'code', 'error')):
        raise HTTPException(400, 'Sign-in could not be verified. Start again.')
    try:
        nonce, verifier = await asyncio.to_thread(auth.consume_flow, params.get('state', ''),
            auth.token_cookie(request.headers.get('cookie', ''), 'login', config))
        code = params.get('code', '')
        if params.get('error') or not code or len(code) > 4096:
            raise ValueError('Authorization denied')
        async with asyncio.timeout(20):
            claims = await auth.exchange_identity(code, verifier, nonce, config)
        value = await asyncio.to_thread(auth.create_login, claims,
            auth.token_cookie(request.headers.get('cookie', ''), 'auth', config), config)
    except HTTPException:
        raise
    except Exception:
        # Never echo provider errors, codes, tokens, credentials, or SQL details.
        response = RedirectResponse('/login?error=signin', status_code=303)
        auth.set_cookie(response, 'login', '', config, 0)
        response.headers['Cache-Control'] = 'no-store'
        return response
    response = RedirectResponse('/', status_code=303)
    auth.set_cookie(response, 'auth', value, config, config['lifetime'])
    auth.set_cookie(response, 'login', '', config, 0)
    response.headers['Cache-Control'] = 'no-store'
    return response


@router.post('/logout')
def logout():
    identity = auth.current_identity.get()
    if not enabled() or not identity:
        raise HTTPException(401, 'Please sign in to continue.')
    with SessionLocal() as db:
        auth.auth_transaction(db)
        db.execute(delete(LoginSession).where(LoginSession.token_hash == identity['token_hash']))
        db.commit()
    response = JSONResponse({'signed_out': True})
    auth.set_cookie(response, 'auth', '', configuration(), 0)
    response.headers['Cache-Control'] = 'no-store'
    return response
