from test_app import client
import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from app.hosting import install_frontend, validate_public_database, _writes
from app.models import SessionLocal, Document, engine


@pytest.fixture
def public(monkeypatch):
    monkeypatch.setenv('PUBLIC_DEMO', 'true')
    monkeypatch.setenv('PUBLIC_COOKIE_SECURE', 'false')
    monkeypatch.setenv('DISCOVER_RESEARCH_ENABLED', 'false')
    monkeypatch.setenv('AI_PROVIDER', 'mock')
    monkeypatch.setenv('NEBIUS_INFERENCE_ENABLED', 'false')
    _writes.clear()
    yield
    _writes.clear()


def test_public_allows_visitor_reset_and_blocks_inference(client,public):
    assert client.get('/api/settings').json()['public_demo'] is True
    assert client.post('/api/documents/1/ai/prepare').status_code == 403
    assert client.post('/api/demo/reset',json={'confirm':False}).status_code == 422
    quiz = client.post('/api/quizzes',json={'document_id':1,'count':1}).json()
    result = client.post(f"/api/quizzes/{quiz['id']}/submit",json={'answers':{quiz['questions'][0]['id']:0}})
    assert result.status_code == 200
    assert client.get('/api/analytics').json()['completed'] == 1
    resources = client.post('/api/discover/search',json={'document_id':1,'topic':'Overfitting'}).json()
    assert resources['youtube']['items'] == resources['research']['items'] == []
    assert resources['research']['status'] == 'disabled'


def test_public_write_limit(client,public):
    for _ in range(30):
        assert client.post('/api/quizzes',json={'document_id':1,'count':1}).status_code == 201
    response = client.post('/api/quizzes',json={'document_id':1})
    assert response.status_code == 429 and response.headers['Retry-After'] == '60'
    assert client.get('/api/health').status_code == 200


def test_public_startup_refuses_uploaded_documents_without_deleting(client,public):
    with SessionLocal() as db:
        row = Document(title='Private fixture',text='private source',pages=['private source'],demo=False)
        db.add(row); db.commit()
        with pytest.raises(RuntimeError,match='uploaded documents'):
            validate_public_database(engine, db, Document)
        assert db.get(Document,row.id).text == 'private source'


def test_public_startup_refuses_wrong_provider_and_primary_database(client,public,monkeypatch):
    with SessionLocal() as db:
        monkeypatch.setenv('AI_PROVIDER','nebius')
        with pytest.raises(RuntimeError,match='MOCK'): validate_public_database(engine,db,Document)
        monkeypatch.setenv('AI_PROVIDER','mock')
        monkeypatch.delenv('DATABASE_URL')
        with pytest.raises(RuntimeError,match='separate disposable'): validate_public_database(engine,db,Document)


def test_production_spa_routes_and_path_boundaries(tmp_path):
    (tmp_path/'index.html').write_text('<html>StudyForge production fixture</html>')
    (tmp_path/'assets').mkdir()
    (tmp_path/'assets'/'app.js').write_text('const fixture = true;')
    app = FastAPI()
    @app.get('/api/health')
    def health(): return {'status':'ok'}
    install_frontend(app,tmp_path)
    with TestClient(app) as c:
        assert c.get('/').status_code == 200
        assert 'StudyForge production' in c.get('/source?document=1&page=2').text
        assert c.get('/quiz').headers['Cache-Control'] == 'no-cache'
        assert c.get('/assets/app.js').text == 'const fixture = true;'
        for path in ('/assets/missing.js', '/api/no-such-endpoint', '/.env', '/%2e%2e/private.txt'):
            assert c.get(path).status_code == 404
        assert c.get('/api/health').json() == {'status':'ok'}


def test_missing_build_is_explicit(tmp_path):
    with pytest.raises(RuntimeError,match='Build the frontend'):
        install_frontend(FastAPI(),tmp_path)


def test_response_headers_and_normal_mode_unchanged(client,monkeypatch):
    monkeypatch.setenv('PUBLIC_DEMO','false')
    response = client.get('/api/documents')
    assert response.headers['X-Content-Type-Options'] == 'nosniff'
    assert response.headers['Cache-Control'] == 'no-store'
    assert client.post('/api/demo/reset',json={'confirm':False}).status_code == 422
