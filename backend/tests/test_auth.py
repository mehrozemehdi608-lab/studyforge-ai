"""Real OAuth protocol/token validation with mocked HTTP, never live Google calls."""
import asyncio
from concurrent.futures import ThreadPoolExecutor
import os
os.environ['DATABASE_URL'] = 'sqlite:///./test-studyforge.db'
import time
from urllib.parse import parse_qs, urlsplit

import httpx
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from joserfc import jwt
from joserfc.jwk import RSAKey
from sqlalchemy import select, func
from app.main import app
from app.models import (Base, engine, SessionLocal, AccountUser, LoginSession, OAuthFlow,
                        AccountRecord, Document, Quiz, VisitorRecord, VisitorSession)
from app.services import auth
from app.auth_config import configuration
from test_app import pdf_bytes

ORIGIN = 'http://127.0.0.1:5173'


@pytest.fixture()
def google(monkeypatch):
    monkeypatch.setenv('AUTH_MODE', 'google')
    monkeypatch.setenv('AUTH_APP_ORIGIN', ORIGIN)
    monkeypatch.setenv('GOOGLE_CLIENT_ID', 'test-client-id')
    monkeypatch.setenv('GOOGLE_CLIENT_SECRET', 'test-client-secret')
    monkeypatch.setenv('AI_PROVIDER', 'mock')
    monkeypatch.setenv('NEBIUS_INFERENCE_ENABLED', 'false')
    monkeypatch.setenv('PUBLIC_DEMO', 'false')
    monkeypatch.setenv('AUTH_SESSION_DAYS', '7')
    monkeypatch.setattr(auth, '_jwks', None)
    key = RSAKey.generate_key(2048, parameters={'kid': 'test-signing-key'})
    state = {'claims': {}, 'calls': [], 'key': key, 'subject': 'google-subject-one'}
    real_oauth, real_http = auth.AsyncOAuth2Client, httpx.AsyncClient

    def handler(request):
        state['calls'].append(str(request.url))
        if str(request.url) == auth.JWKS_URL:
            return httpx.Response(200, json={'keys': [key.as_dict(private=False)]})
        assert str(request.url) == auth.TOKEN_URL
        body = parse_qs(request.content.decode())
        assert body['grant_type'] == ['authorization_code']
        assert body['redirect_uri'] == [ORIGIN + '/api/auth/google/callback']
        assert len(body['code_verifier'][0]) == 43
        assert body['client_secret'] == ['test-client-secret']
        if state.get('failure'):
            return httpx.Response(401, json={'error': 'invalid_client'})
        if state.get('timeout'):
            raise httpx.ReadTimeout('Mock timeout', request=request)
        if state.get('invalid_json'):
            return httpx.Response(200, text='invalid json')
        claims = dict(iss='https://accounts.google.com', sub=state['subject'], aud='test-client-id',
            exp=int(time.time()) + 3600, iat=int(time.time()), nonce=state['nonce'],
            email='learner@example.test', email_verified=True, name='Ada Learner',
            picture='https://lh3.googleusercontent.com/test-profile')
        claims.update(state['claims'])
        raw = state['raw_token'] if 'raw_token' in state else jwt.encode({'alg': 'RS256', 'kid': 'test-signing-key'}, claims, state.get('signing_key', key))
        return httpx.Response(200, json={'access_token': 'test-access', 'token_type': 'Bearer', 'id_token': raw})

    transport = httpx.MockTransport(handler)
    monkeypatch.setattr(auth, 'AsyncOAuth2Client', lambda *a, **kw: real_oauth(*a, transport=transport, **kw))
    monkeypatch.setattr(auth, 'HttpClient', lambda *a, **kw: real_http(*a, transport=transport, **kw))
    Base.metadata.drop_all(engine)
    with TestClient(app, base_url=ORIGIN) as client:
        state['client'] = client
        yield state
    Base.metadata.drop_all(engine)


def begin(google, client=None):
    client = client or google['client']
    response = client.get('/api/auth/google/start', follow_redirects=False)
    assert response.status_code == 303
    params = parse_qs(urlsplit(response.headers['location']).query)
    assert params['scope'] == ['openid email profile']
    assert params['code_challenge_method'] == ['S256']
    assert 'code_challenge' in params and params['prompt'] == ['select_account']
    with SessionLocal() as db:
        flow = db.get(OAuthFlow, auth.digest(params['state'][0]))
        google['nonce'] = flow.nonce
    return params['state'][0]


def login(google, client=None):
    client = client or google['client']
    state = begin(google, client)
    response = client.get('/api/auth/google/callback', params={'state': state, 'code': 'test-code'}, follow_redirects=False)
    assert response.status_code == 303 and response.headers['location'] == '/'
    session = client.get('/api/auth/session').json()
    assert session['user']['display_name'] == 'Ada Learner'
    client.headers.update({'Origin': ORIGIN, 'X-CSRF-Token': session['csrf_token']})
    return session


@pytest.mark.parametrize('path', ['/api/documents', '/api/documents/1/concepts', '/api/analytics', '/api/settings',
    '/api/quizzes/1', '/api/discover/topics', '/api/discover/search', '/openapi.json'])
def test_unauthenticated_apis_are_protected(google, path):
    assert google['client'].get(path).status_code == 401


def test_real_protocol_session_returning_user_and_logout(google):
    client = google['client']
    first = login(google)
    cookie = client.cookies.get('studyforge-local-auth')
    assert client.get('/api/auth/session').json() == first
    assert client.get('/api/documents').status_code == 200
    with SessionLocal() as db:
        stored = db.get(LoginSession, auth.digest(cookie))
        assert 6.9 * 86400 < stored.expires_at - time.time() <= 7 * 86400
        assert cookie not in stored.token_hash
        assert db.scalar(select(func.count()).select_from(AccountUser)) == 1
    second = login(google)
    assert second['user']['id'] == first['user']['id']
    assert client.cookies.get('studyforge-local-auth') != cookie
    with SessionLocal() as db:
        assert db.get(LoginSession, auth.digest(cookie)) is None
    assert client.post('/api/auth/logout', json={}).status_code == 200
    assert client.get('/api/auth/session').json()['user'] is None
    assert client.get('/api/documents').status_code == 401
    assert client.get('/api/documents', headers={'Cookie': 'studyforge-local-auth=' + cookie}).status_code == 401


@pytest.mark.parametrize('change', [
    {'iss': 'https://attacker.example'}, {'iss': ['https://accounts.google.com']},
    {'aud': 'other-client'}, {'aud': ['test-client-id', 'other']}, {'azp': 'other-client'},
    {'exp': 0}, {'exp': True}, {'iat': int(time.time()) + 1000}, {'sub': ''}, {'sub': ['wrong']},
    {'nonce': 'wrong-nonce'}, {'email_verified': False}, {'email_verified': 'true'}, {'email': None},
    {'at_hash': 'wrong-binding'}, {'nbf': int(time.time()) + 1000},
])
def test_invalid_signed_identity_rejected(google, change):
    google['claims'] = change
    client = google['client']
    state = begin(google)
    response = client.get('/api/auth/google/callback', params={'state': state, 'code': 'test-code'}, follow_redirects=False)
    assert response.headers['location'] == '/login?error=signin'
    assert client.get('/api/auth/session').json()['user'] is None
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(AccountUser)) == 0


def test_invalid_signature_and_provider_failure(google):
    google['signing_key'] = RSAKey.generate_key(2048)
    state = begin(google)
    response = google['client'].get('/api/auth/google/callback', params={'state': state, 'code': 'test-code'}, follow_redirects=False)
    assert response.headers['location'] == '/login?error=signin'
    google['failure'] = True
    state = begin(google)
    response = google['client'].get('/api/auth/google/callback', params={'state': state, 'code': 'test-code'}, follow_redirects=False)
    assert response.headers['location'] == '/login?error=signin'


@pytest.mark.parametrize('failure', ['timeout', 'invalid_json', 'missing_token', 'malformed_token', 'wrong_algorithm'])
def test_token_endpoint_errors_and_algorithms_fail_closed(google, failure):
    if failure == 'missing_token': google['raw_token'] = None
    elif failure == 'malformed_token': google['raw_token'] = 'invalid.jwt.value'
    elif failure == 'wrong_algorithm':
        from joserfc.jwk import OctKey
        google['raw_token'] = jwt.encode({'alg': 'HS256'}, {'sub': 'forged-subject'}, OctKey.generate_key(256))
    else: google[failure] = True
    state = begin(google)
    response = google['client'].get('/api/auth/google/callback', params={'state': state, 'code': 'test-code'}, follow_redirects=False)
    assert response.headers['location'] == '/login?error=signin'
    assert google['client'].get('/api/documents').status_code == 401


def test_browser_state_expiry_replay_and_open_redirect(google):
    client = google['client']
    state = begin(google)
    assert client.get('/api/auth/google/callback?state=wrong&code=test', follow_redirects=False).status_code == 400
    with TestClient(app, base_url=ORIGIN) as other:
        assert other.get('/api/auth/google/callback', params={'state': state, 'code': 'test-code'}, follow_redirects=False).status_code == 400
    response = client.get('/api/auth/google/callback', params={'state': state, 'code': 'test-code', 'next': 'https://evil.example'}, follow_redirects=False)
    assert response.headers['location'] == '/'
    assert client.get('/api/auth/google/callback', params={'state': state, 'code': 'test-code'}, follow_redirects=False).status_code == 400
    state = begin(google)
    with SessionLocal() as db:
        db.get(OAuthFlow, auth.digest(state)).expires_at = time.time() - 1
        db.commit()
    assert client.get('/api/auth/google/callback', params={'state': state, 'code': 'test-code'}, follow_redirects=False).status_code == 400
    assert client.get('/api/auth/google/callback?state=a&state=b&code=c', follow_redirects=False).status_code == 400


def test_mutations_require_session_bound_csrf_and_origin(google):
    login(google)
    client = google['client']
    for headers in ({'X-CSRF-Token': ''}, {'Origin': 'https://evil.example'}, {'Sec-Fetch-Site': 'cross-site'}):
        assert client.post('/api/auth/logout', json={}, headers=headers).status_code == 403
        assert client.post('/api/demo/reset', json={'confirm': True}, headers=headers).status_code == 403
    assert client.get('/api/auth/session').json()['user']


def test_user_isolation_persistent_uploads_quizzes_and_reset(google):
    from app.services.public_demo import cleanup
    a = google['client']
    sa = login(google)
    upload = a.post('/api/documents', files={'file': ('notes.pdf', pdf_bytes('Gravity is the attraction between bodies with mass.\nVelocity is the rate of change of displacement.'))})
    assert upload.status_code == 201
    doc = upload.json()
    qa = a.post('/api/quizzes', json={'document_id': doc['id'], 'count': 2}).json()
    sample = next(d['id'] for d in a.get('/api/documents').json() if d['demo'])
    demo_quiz = a.post('/api/quizzes', json={'document_id': sample, 'count': 1}).json()
    answers = {q['id']: 0 for q in qa['questions']}
    assert a.post(f"/api/quizzes/{qa['id']}/submit", json={'answers': answers}).status_code == 200
    with TestClient(app, base_url=ORIGIN) as b:
        google['subject'] = 'google-subject-two'
        sb = login(google, b)
        assert sb['user']['id'] != sa['user']['id']  # Same email never merges Google subjects.
        assert all(d['demo'] for d in b.get('/api/documents').json())
        assert b.get(f"/api/documents/{doc['id']}/concepts").status_code == 404
        assert b.get(f"/api/documents/{doc['id']}/quiz-topics").status_code == 404
        assert b.get('/api/discover/topics', params={'document_id': doc['id']}).status_code == 404
        assert b.post('/api/discover/search', json={'document_id': doc['id'], 'topic': 'Gravity'}).status_code == 404
        assert b.post('/api/quizzes', json={'document_id': doc['id'], 'count': 1}).status_code == 404
        assert b.get(f"/api/quizzes/{qa['id']}").status_code == 404
        assert b.post(f"/api/quizzes/{qa['id']}/submit", json={'answers': answers}).status_code == 404
        assert b.get('/api/analytics').json()['completed'] == 0
        assert b.post('/api/demo/reset', json={'confirm': True}).status_code == 200
        assert a.get('/api/analytics').json()['completed'] == 1
        with SessionLocal() as db:
            assert db.get(Quiz, demo_quiz['id']).questions
        # Reset A's bundled sample only; A's uploaded quiz and B's sample survive.
        qb = b.post('/api/quizzes', json={'document_id': sample, 'count': 1}).json()
        assert a.post('/api/demo/reset', json={'confirm': True}).status_code == 200
        with SessionLocal() as db:
            assert db.get(Quiz, demo_quiz['id']).questions == []
            assert db.get(Quiz, qb['id']).questions
            assert db.get(Quiz, qa['id']).result
    with SessionLocal() as db:
        # Expiring credentials must not erase persistent study records.
        cleanup(db, now=time.time() + 31 * 86400)
        assert db.get(Document, doc['id']) and db.get(Quiz, qa['id']).result
        assert db.scalar(select(func.count()).select_from(AccountRecord)) == 4
    assert a.get('/api/documents').status_code == 401
    google['subject'] = 'google-subject-one'
    login(google)
    assert any(d['id'] == doc['id'] for d in a.get('/api/documents').json())
    assert a.get('/api/analytics').json()['completed'] == 1


def test_additive_migration_preserves_legacy_and_cleanup(google):
    from app.migrations import migrate_accounts
    from app.services.public_demo import cleanup
    with SessionLocal() as db:
        doc = Document(title='Legacy notes', text='Original source', pages=['Original source'], demo=False)
        db.add(doc); db.flush()
        doc_id = doc.id
        db.add(VisitorSession(token_hash='a' * 64, expires_at=0))
        db.add(VisitorRecord(kind='document', record_id=doc_id, owner='a' * 64)); db.commit()
    with engine.begin() as connection:
        migrate_accounts(connection); migrate_accounts(connection)
    with SessionLocal() as db:
        cleanup(db, now=time.time() + 86400)
        assert db.get(Document, doc_id).text == 'Original source'
        assert db.get(VisitorRecord, ('document', doc_id)) is not None
    login(google)
    assert not any(d['id'] == doc_id for d in google['client'].get('/api/documents').json())


def test_flow_consumed_once_under_concurrency(google):
    state, browser, _, _ = auth.start_flow()
    def consume():
        try:
            auth.consume_flow(state, browser)
            return True
        except HTTPException:
            return False
    with ThreadPoolExecutor(max_workers=2) as pool:
        assert sorted(pool.map(lambda _: consume(), range(2))) == [False, True]


def test_shared_signin_rate_budget(google):
    from app.models import DemoBudget
    with SessionLocal() as db:
        db.add(DemoBudget(id=2, hits=30, window=int(time.time() // 60)))
        db.commit()
    assert google['client'].get('/api/auth/google/start', follow_redirects=False).status_code == 429


def test_upload_size_and_personal_capacity_still_apply(google):
    login(google)
    client = google['client']
    assert client.post('/api/documents', files={'file': ('large.pdf', b'%PDF-' + b'x' * (4 * 1024**2))}).status_code == 413
    assert client.post('/api/documents', files={'file': ('broken.pdf', b'%PDF-broken')}).status_code == 422
    # Ownership is committed only after successful validation/extraction.
    with SessionLocal() as db:
        assert db.scalar(select(func.count()).select_from(AccountRecord)) == 0
    for i in range(3):
        assert client.post('/api/documents', files={'file': (f'notes{i}.pdf', pdf_bytes('Gravity is the attraction between objects with mass.'))}).status_code == 201
    assert client.post('/api/documents', files={'file': ('fourth.pdf', pdf_bytes('Gravity is attraction between objects.'))}).status_code == 429


def test_configuration_missing_credentials_is_fail_closed(google, monkeypatch):
    monkeypatch.delenv('GOOGLE_CLIENT_SECRET')
    session = google['client'].get('/api/auth/session').json()
    assert session == {'mode': 'google', 'configured': False, 'user': None}
    assert google['client'].get('/api/documents').status_code == 401
    assert google['client'].get('/api/auth/google/start').status_code == 503


@pytest.mark.parametrize('origin', ['http://example.com', 'https://site.test/path', 'https://user@site.test', 'https://site.test?x=1', '//site.test'])
def test_untrusted_origin_configuration_rejected(google, monkeypatch, origin):
    monkeypatch.setenv('AUTH_APP_ORIGIN', origin)
    with pytest.raises(ValueError): configuration()


def test_secure_cookie_and_profile_validation(google, monkeypatch):
    monkeypatch.setenv('AUTH_APP_ORIGIN', 'https://studyforge-ai-virid.vercel.app')
    response = google['client'].get('/api/auth/google/start', follow_redirects=False)
    cookie = response.headers['set-cookie']
    assert '__Host-studyforge-login=' in cookie and 'Secure' in cookie and 'HttpOnly' in cookie and 'SameSite=lax' in cookie
    assert auth.safe_picture('https://evil.example/pic') is None
    assert auth.safe_picture('javascript:alert(1)') is None
    assert auth.safe_picture('https://user@lh3.googleusercontent.com/pic') is None


def test_disabled_mode_remains_existing_workspace(google, monkeypatch):
    monkeypatch.setenv('AUTH_MODE', 'disabled')
    assert google['client'].get('/api/auth/session').json()['mode'] == 'disabled'
    assert google['client'].get('/api/documents').status_code == 200
    assert not google['calls']
