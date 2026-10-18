import os
os.environ['DATABASE_URL'] = 'sqlite:///./test-studyforge.db'
import pytest
import pymupdf
from fastapi.testclient import TestClient
from app.main import app
from app.models import Base, engine
from app.services.providers import MockAIProvider, NebiusAIProvider
@pytest.fixture()
def client():
    Base.metadata.drop_all(engine)
    with TestClient(app) as c: yield c
    Base.metadata.drop_all(engine)
def pdf_bytes(text):
    doc = pymupdf.open(); page = doc.new_page(); page.insert_text((50,50), text)
    data = doc.tobytes(); doc.close(); return data
def test_demo_flow_and_no_answer_leak(client):
    docs = client.get('/api/documents').json()
    assert len(docs) == 1 and docs[0]['demo']
    concepts = client.get(f"/api/documents/{docs[0]['id']}/concepts").json()
    assert len([c for c in concepts if c['definition']]) == 8
    q = client.post('/api/quizzes', json={'document_id':docs[0]['id'],'count':5}).json()
    assert len(q['questions']) == 5
    assert all('correct' not in x and 'explanation' not in x for x in q['questions'])
    answers = {x['id']: 0 for x in q['questions']}
    assert client.post(f"/api/quizzes/{q['id']}/submit",json={'answers':{}}).status_code == 422
    result = client.post(f"/api/quizzes/{q['id']}/submit",json={'answers':answers}).json()
    assert len(result['details']) == 5
    assert client.post(f"/api/quizzes/{q['id']}/submit",json={'answers':answers}).json() == result
    a = client.get('/api/analytics').json()
    assert a['completed'] == 1 and a['weak'] > 0
    assert sum(t['total'] for t in a['topics']) == 5
    q2 = client.post('/api/quizzes',json={'document_id':docs[0]['id'],'count':1}).json()
    assert q2['questions'][0]['topic'] in [t['topic'] for t in a['topics'] if t['accuracy'] == 0]
def test_pdf_upload_validation(client):
    assert client.post('/api/documents',files={'file':('a.txt',b'no')}).status_code == 415
    assert client.post('/api/documents',files={'file':('a.pdf',b'not pdf')}).status_code == 415
    assert client.post('/api/documents',files={'file':('blank.pdf',pdf_bytes(''))}).status_code == 422
    assert client.post('/api/documents',files={'file':('large.pdf',b'%PDF-'+b'a'*10_485_760)}).status_code == 413
    response = client.post('/api/documents',files={'file':('notes.pdf',pdf_bytes('Gravity is the attraction between bodies with mass.\nVelocity is the rate of change of displacement.'))})
    assert response.status_code == 201
    d = response.json(); assert not d['demo'] and 'Gravity' in d['text']
    c = client.get(f"/api/documents/{d['id']}/concepts").json()
    assert all(x['excerpt'] in d['text'] and x['page'] == 1 for x in c)
    quiz = client.post('/api/quizzes', json={'document_id': d['id'], 'count': 5}).json()
    assert len(quiz['questions']) == 2
    definitions = {x['topic']: x['definition'] for x in c}
    answers = {q['id']: q['options'].index(definitions[q['topic']]) for q in quiz['questions']}
    result = client.post(f"/api/quizzes/{quiz['id']}/submit", json={'answers': answers}).json()
    assert result['score'] == 100
    assert all(row['explanation'] in d['text'] for row in result['details'])
def test_missing_resources_and_limits(client):
    assert client.get('/api/documents/999/concepts').status_code == 404
    assert client.post('/api/quizzes',json={'document_id':1,'count':21}).status_code == 422
    assert client.post('/api/quizzes/999/submit',json={'answers':{}}).status_code == 404
def test_no_invented_definitions():
    ai = MockAIProvider()
    concepts = ai.extract_concepts(['A short heading\nSome unrelated prose with no explicit definition pattern.'])
    assert all(c['definition'] is None for c in concepts)
    assert ai.generate_quiz(concepts) == []
    assert ai.generate_quiz(ai.extract_concepts(['Gravity is the attraction between bodies with mass.'])) == []
def test_nebius_does_not_call_network():
    from fastapi import HTTPException
    with pytest.raises(HTTPException,match='NotConfigured'): NebiusAIProvider().extract_concepts([])
def test_topic_filter_and_answers_are_grounded(client):
    concepts = client.get('/api/documents/1/concepts').json()
    topic = next(c['topic'] for c in concepts if c['definition'])
    q = client.post('/api/quizzes',json={'document_id':1,'topics':[topic],'count':20}).json()
    assert len(q['questions']) == 1 and q['questions'][0]['topic'] == topic
    question = q['questions'][0]
    definition = next(c['definition'] for c in concepts if c['topic'] == topic)
    answer = question['options'].index(definition)
    result = client.post(f"/api/quizzes/{q['id']}/submit",json={'answers':{question['id']:answer}})
    assert result.status_code == 200 and result.json()['score'] == 100
    assert client.post('/api/quizzes',json={'document_id':1,'topics':['Nonexistent topic']}).status_code == 422

def test_unreadable_pdf_and_provider_configuration(client, monkeypatch):
    assert client.post('/api/documents',files={'file':('bad.pdf',b'%PDF-1.7 invalid structure')}).status_code == 422
    monkeypatch.setenv('AI_PROVIDER','nebius')
    assert client.get('/api/settings').json()['status'] == 'NotConfigured'
    response = client.get('/api/documents/1/concepts')
    assert response.status_code == 503 and 'NotConfigured' in response.json()['detail']

