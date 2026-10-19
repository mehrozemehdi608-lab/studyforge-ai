import asyncio
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import os
import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from test_app import client, pdf_bytes
from app.main import app
from app.models import Document, Quiz, SessionLocal, VisitorSession, VisitorRecord, DemoBudget, engine
from app.services import public_demo as public
from app.services.pdf import extract, bounded_extract, _parser
import app.routers.api as routes


@pytest.fixture
def visitors(client, monkeypatch):
    monkeypatch.setenv('PUBLIC_DEMO', 'true')
    monkeypatch.setenv('PUBLIC_COOKIE_SECURE', 'false')
    monkeypatch.setenv('AI_PROVIDER', 'mock')
    monkeypatch.setenv('NEBIUS_INFERENCE_ENABLED', 'false')
    monkeypatch.setenv('DISCOVER_RESEARCH_ENABLED', 'false')
    monkeypatch.setattr(routes, 'bounded_extract', lambda data: extract(data, 20, 100_000))
    second = TestClient(app)
    yield client, second
    second.close()


def upload(client):
    return client.post('/api/documents', files={'file':('test-notes.pdf', pdf_bytes(
        'Alpha is the first explicit definition in these synthetic notes.\nBeta is the second distinct definition in these synthetic notes.'),'application/pdf')})


def quiz(client, did=1):
    response = client.post('/api/quizzes',json={'document_id':did,'count':2})
    assert response.status_code == 201, response.text
    return response.json()


def complete(client, q):
    response = client.post(f"/api/quizzes/{q['id']}/submit",json={'answers':{v['id']:0 for v in q['questions']}})
    assert response.status_code == 200, response.text
    return response.json()


def test_documents_quizzes_sources_and_discover_are_server_isolated(visitors):
    a,b = visitors
    response = upload(a); assert response.status_code == 201
    did = response.json()['id']; q = quiz(a,did); complete(a,q)
    assert [d['id'] for d in b.get('/api/documents').json()] == [1]
    for path in (f'/api/documents/{did}/concepts', f'/api/documents/{did}/quiz-topics',
                 f'/api/discover/topics?document_id={did}',f"/api/quizzes/{q['id']}"):
        assert b.get(path).status_code == 404
    assert b.post('/api/quizzes',json={'document_id':did}).status_code == 404
    assert b.post('/api/discover/search',json={'document_id':did,'topic':'Alpha'}).status_code == 404
    assert b.post(f"/api/quizzes/{q['id']}/submit",json={'answers':{}}).status_code == 404
    assert a.get('/api/analytics').json()['completed'] == 1
    assert b.get('/api/analytics').json()['completed'] == 0
    assert b.get('/api/analytics').json()['topics'] == []


def test_sample_attempts_and_reset_are_isolated_and_upload_history_survives(visitors):
    a,b = visitors
    did = upload(a).json()['id']
    own_upload = quiz(a,did); result = complete(a,own_upload)
    own_sample, other_sample = quiz(a),quiz(b)
    complete(a,own_sample); other_result = complete(b,other_sample)
    assert a.post('/api/demo/reset',json={'confirm':False}).status_code == 422
    assert a.post('/api/demo/reset',json={'confirm':True}).json()['reset_quizzes'] == 1
    assert a.get(f"/api/quizzes/{own_sample['id']}").status_code == 410
    assert b.get(f"/api/quizzes/{other_sample['id']}").json()['result'] == other_result
    assert a.get(f"/api/quizzes/{own_upload['id']}").json()['result'] == result
    assert a.post('/api/documents/1/ai/prepare').status_code == 403


def test_expiry_rotates_session_and_removes_only_expired_owned_rows(visitors):
    a,b = visitors
    did=upload(a).json()['id']; q=quiz(a,did); complete(a,q)
    qb=quiz(b); complete(b,qb)
    with SessionLocal() as db:
        owner=db.scalar(select(VisitorRecord.owner).where(VisitorRecord.kind=='document',VisitorRecord.record_id==did))
        db.execute(update(VisitorSession).where(VisitorSession.token_hash==owner).values(expires_at=time.time()-1)); db.commit()
    assert [d['id'] for d in a.get('/api/documents').json()]==[1]
    assert a.get(f"/api/quizzes/{q['id']}").status_code==404
    assert b.get('/api/analytics').json()['completed']==1
    with SessionLocal() as db:
        assert db.get(Document,did) is None and db.get(Quiz,q['id']) is None
        assert db.get(Document,1).demo
        assert db.scalar(select(VisitorRecord).where(VisitorRecord.owner==owner)) is None


def test_secure_cookie_and_forged_session_cannot_access_progress(visitors,monkeypatch):
    a,_=visitors
    monkeypatch.setenv('PUBLIC_COOKIE_SECURE','true')
    secure=TestClient(app,base_url='https://testserver')
    response=secure.get('/api/settings')
    header=response.headers['set-cookie']
    assert 'HttpOnly' in header and 'Secure' in header and 'SameSite=Strict' in header and 'Path=/' in header
    token=secure.cookies.get('__Host-studyforge')
    q=quiz(secure); complete(secure,q)
    with SessionLocal() as db:
        assert db.get(VisitorSession,hashlib.sha256(token.encode()).hexdigest())
        assert db.get(VisitorSession,token) is None
    forged=TestClient(app,base_url='https://testserver')
    forged.cookies.set('__Host-studyforge','A'*43)
    assert forged.get(f"/api/quizzes/{q['id']}").status_code==404
    assert secure.get('/api/analytics').json()['completed']==1
    secure.close(); forged.close()


@pytest.mark.parametrize('name,data,expected',[
    ('notes.txt',b'no',415),('notes.pdf',b'not pdf',415),
    ('bad.pdf',b'%PDF- malformed',422),('scan.pdf',pdf_bytes(''),422),
    ('big.pdf',b'%PDF-'+b'a'*(2*1024**2),413)], ids=['extension','signature','malformed','scan','oversize'])
def test_public_file_validation(visitors,name,data,expected):
    response=visitors[0].post('/api/documents',files={'file':(name,data)})
    assert response.status_code==expected
    assert 'Traceback' not in response.text and 'C:\\' not in response.text


def test_page_character_limits_and_real_disposable_parser():
    import pymupdf
    with pymupdf.open() as doc:
        for _ in range(21): doc.new_page()
        data=doc.tobytes()
    with pytest.raises(HTTPException) as exc: extract(data,20,100_000)
    assert exc.value.status_code==422
    with pytest.raises(HTTPException) as exc: extract(pdf_bytes('X'*100),20,10)
    assert exc.value.status_code==413
    assert 'Alpha' in bounded_extract(pdf_bytes('Alpha is a sufficiently long explicit definition for this test.'))[0]


def test_parser_timeout_and_concurrency_are_bounded():
    assert _parser.acquire(blocking=False)
    try:
        with pytest.raises(HTTPException) as exc: bounded_extract(b'%PDF-')
        assert exc.value.status_code==503
    finally: _parser.release()
    with pytest.raises(HTTPException) as exc:
        bounded_extract(pdf_bytes('A long enough definition that is safe to read from this PDF.'),timeout=0)
    assert exc.value.status_code==408


def test_body_stream_limits_cross_site_and_memory_failure(visitors,monkeypatch):
    a,_=visitors
    assert a.post('/api/quizzes',content=b'x'*40000).status_code==413
    assert a.post('/api/quizzes',json={'document_id':1},headers={'Origin':'https://evil.example'}).status_code==403
    assert a.post('/api/quizzes',json={'document_id':1},headers={'Sec-Fetch-Site':'cross-site'}).status_code==403
    def failed(data): raise MemoryError()
    monkeypatch.setattr(routes,'bounded_extract',failed)
    response=upload(a)
    assert response.status_code==503 and 'MemoryError' not in response.text


def test_capacity_and_actual_storage_budget(visitors,monkeypatch):
    a,b=visitors
    for _ in range(3): assert upload(a).status_code==201
    assert upload(a).status_code==429
    monkeypatch.setattr(public,'MAX_DOCUMENTS',4)
    assert upload(b).status_code==429
    monkeypatch.setattr(public,'MAX_DOCUMENTS',100)
    monkeypatch.setattr(public,'storage_bytes',lambda db:25*1024**2)
    assert upload(b).status_code==507
    assert len(b.get('/api/documents').json())==1
    with SessionLocal() as db:
        assert db.connection().exec_driver_sql('PRAGMA max_page_count').scalar()*4096==32*1024**2


def test_database_lease_blocks_an_independent_instance_and_recovers(visitors):
    a,_=visitors
    held=public.take_write_lease()
    try:
        assert a.post('/api/quizzes',json={'document_id':1}).status_code==503
        with SessionLocal() as db:
            db.execute(update(DemoBudget).where(DemoBudget.id==1).values(lease_until=time.time()-1)); db.commit()
        assert a.post('/api/quizzes',json={'document_id':1}).status_code==201
    finally: public.release_write_lease(held)


def test_concurrent_sessions_do_not_share_or_overwrite_attempts(visitors):
    clients=list(visitors)
    for c in clients: c.get('/api/settings')
    def run(c): return c.post('/api/quizzes',json={'document_id':1,'count':1})
    with ThreadPoolExecutor(max_workers=2) as pool: responses=list(pool.map(run,clients))
    assert all(r.status_code in (201,503) for r in responses)
    for i,response in enumerate(responses):
        if response.status_code==201:
            q=response.json()
            assert clients[1-i].get(f"/api/quizzes/{q['id']}").status_code==404
            complete(clients[i],q)


def test_public_crossref_can_return_real_typed_metadata_and_youtube_stays_fallback(visitors,monkeypatch):
    from app.services.discover import DiscoverService
    calls=[]
    def section(self,name,topic,db):
        calls.append(name)
        return {'items':[], 'status':'live','notice':'Verified HTTP fixture: empty results.',
                'search_url':'https://search.crossref.org/?q=test','fetched_at':'2026-10-18T00:00:00Z'}
    monkeypatch.setattr(DiscoverService,'section',section)
    result=visitors[0].post('/api/discover/search',json={'document_id':1,'topic':'Overfitting','demo':True}).json()
    assert calls==['research']
    assert result['research']['status']=='live' and result['youtube']['items']==[]
    assert result['youtube']['status']=='setup'


def test_vercel_refuses_sqlite_before_opening_it(tmp_path):
    env=dict(os.environ,VERCEL='1',PUBLIC_DEMO='true',DATABASE_URL='sqlite:///'+str(tmp_path/'must-not-exist.db'))
    root=Path(__file__).resolve().parents[2]
    result=subprocess.run([sys.executable,'-c','import backend.app.vercel'],cwd=root,env=env,capture_output=True,text=True)
    assert result.returncode!=0 and 'dedicated shared PostgreSQL' in result.stderr
    assert not (tmp_path/'must-not-exist.db').exists()


def test_native_vercel_entrypoint_serves_spa_and_keeps_unknown_api_404(tmp_path):
    root=Path(__file__).resolve().parents[2]
    # Backend tests must also run in a fresh checkout before npm build.
    # Rehearse the actual entrypoint in an isolated source tree with a tiny
    # static fixture; browser QA separately exercises the real Vite bundle.
    import shutil
    shutil.copytree(root/'backend/app',tmp_path/'backend/app',ignore=shutil.ignore_patterns('__pycache__'))
    frontend=tmp_path/'frontend/dist'
    frontend.mkdir(parents=True)
    (frontend/'index.html').write_text('<!doctype html><html><body>Static routing fixture</body></html>')
    env=dict(os.environ, PUBLIC_DEMO='true', PUBLIC_COOKIE_SECURE='false', AI_PROVIDER='mock',
             NEBIUS_INFERENCE_ENABLED='false', DISCOVER_RESEARCH_ENABLED='false',
             DATABASE_URL='sqlite:///'+str(tmp_path/'routing.db'))
    env.pop('VERCEL',None)
    code='''
from fastapi.testclient import TestClient
from backend.app.vercel import app
with TestClient(app) as client:
    assert client.get('/api/health').json() == {'status':'ok'}
    for path in ('/','/documents?document=1','/source?document=1&page=2','/quiz','/discover','/settings'):
        response=client.get(path,headers={'Accept':'text/html'})
        assert response.status_code==200 and '<!doctype html>' in response.text.lower(), path
    for path in ('/api/missing','/assets/missing.js','/.env','/backend/studyforge.db'):
        assert client.get(path,headers={'Accept':'text/html'}).status_code==404, path
    assert client.get('/api/settings').json()['public_demo']
print('Native frontend/API routing passed; local adapter, not a cloud deployment.')
'''
    result=subprocess.run([sys.executable,'-c',code],cwd=tmp_path,env=env,capture_output=True,text=True)
    assert result.returncode==0, result.stderr[-2000:]


def test_postgresql_json_and_ownership_sql_compile_without_sqlite_assumptions():
    from sqlalchemy.dialects.postgresql import dialect
    from sqlalchemy import JSON
    with SessionLocal() as db:
        db.info['visitor']='test-owner'
        queries=(public.documents_query(db), public.quizzes_query(db),
                 update(Quiz).where(Quiz.questions != [], Quiz.result == JSON.NULL).values(result={'score':0}))
        for query in queries:
            assert str(query.compile(dialect=dialect()))
    assert str(Quiz.__table__.c.questions.type.compile(dialect=dialect()))=='JSONB'


def test_session_capacity_and_failing_database_return_sanitized_errors(visitors,monkeypatch):
    a,b=visitors
    a.get('/api/settings')
    monkeypatch.setattr(public,'MAX_SESSIONS',1)
    assert b.get('/api/documents').status_code==503
    from sqlalchemy.exc import OperationalError
    def unavailable(*args,**kwargs): raise OperationalError('private filesystem or DSN',{},Exception('secret'))
    monkeypatch.setattr(public,'resolve_session',unavailable)
    response=a.get('/api/analytics')
    assert response.status_code==503 and 'secret' not in response.text and 'filesystem' not in response.text
