"""All inference responses are local MockTransport fixtures. Never uses sockets."""
import json
import httpx
import pytest
from fastapi import HTTPException
from app.services.nebius import NebiusAIProvider
from app.services.providers import MockAIProvider, AIProvider
from test_app import client


@pytest.fixture(autouse=True)
def forbid_real_inference(monkeypatch):
    def forbidden(*args, **kwargs):
        pytest.fail('Real network transport is forbidden in inference tests')
    monkeypatch.setattr(httpx.HTTPTransport, 'handle_request', forbidden)

PAGES = ['Gravity is the attraction between bodies with mass.\nVelocity is the rate of change of displacement.\nAcceleration is the rate of change of velocity.\nMomentum is the product of mass and velocity.']


@pytest.fixture
def configured(monkeypatch):
    monkeypatch.setenv('NEBIUS_MODEL', 'nvidia/test-only-nemotron-fixture')
    monkeypatch.setenv('NEBIUS_API_KEY', 'offline-test-secret')
    monkeypatch.setenv('NEBIUS_INFERENCE_ENABLED', 'true')
    monkeypatch.setenv('NEBIUS_BASE_URL', 'https://example.invalid/v1/')


def concept_data():
    return [{k: c[k] for k in ('topic', 'definition', 'excerpt', 'page')}
            for c in MockAIProvider().extract_concepts(PAGES) if c['definition']]


def question_data(concepts):
    return [dict(topic=c['topic'], prompt=f"According to the notes, which definition belongs to {c['topic']}?",
                 options=[o['definition'] for o in concepts], correct=i,
                 explanation=c['excerpt'], excerpt=c['excerpt'], page=c['page'])
            for i, c in enumerate(concepts)]


def completion(value, **overrides):
    return {'choices': [{'finish_reason': 'stop', 'message': {'content': json.dumps(value)}, **overrides}]}


def fake(handler):
    return NebiusAIProvider(transport=httpx.MockTransport(handler))


def test_success_and_documented_wire_format(configured):
    requests = []
    def handle(request):
        requests.append(request)
        body = json.loads(request.content)
        assert str(request.url) == 'https://example.invalid/v1/chat/completions'
        assert request.headers['authorization'] == 'Bearer offline-test-secret'
        assert body['model'] == 'nvidia/test-only-nemotron-fixture'
        schema = body['response_format']['json_schema']
        assert body['response_format']['type'] == 'json_schema' and schema['strict'] is True
        assert schema['schema']['additionalProperties'] is False
        data = {'concepts': concept_data()} if len(requests) == 1 else {'questions': question_data(concepts)}
        return httpx.Response(200, json=completion(data))
    ai = fake(handle)
    assert isinstance(ai, AIProvider)
    concepts = ai.extract_concepts(PAGES)
    questions = ai.generate_quiz(concepts)
    assert len(concepts) == len(questions) == 4
    for c, q in zip(concepts, questions):
        assert q['options'][q['correct']] == c['definition']
        assert q['explanation'] in PAGES[0] and q['kind'] == 'nebius-extractive'


@pytest.mark.parametrize('status,expected,word', [(401,503,'authentication'), (403,503,'authentication'), (429,429,'rate limit'), (404,502,'model'), (400,502,'structured-output'), (422,502,'structured-output'), (503,502,'unavailable'), (302,502,'unavailable')])
def test_http_errors_redact_remote_body(configured, status, expected, word):
    ai = fake(lambda request: httpx.Response(status, text='offline-test-secret malicious server detail'))
    with pytest.raises(HTTPException) as error:
        ai.extract_concepts(PAGES)
    assert error.value.status_code == expected and word in error.value.detail
    assert 'secret' not in error.value.detail and 'malicious' not in error.value.detail


@pytest.mark.parametrize('exception,expected', [(httpx.ReadTimeout,504), (httpx.ConnectError,502)])
def test_transport_failures_no_retries(configured, exception, expected):
    calls = []
    def handle(request):
        calls.append(request)
        raise exception('secret', request=request)
    with pytest.raises(HTTPException) as error:
        fake(handle).extract_concepts(PAGES)
    assert error.value.status_code == expected and len(calls) == 1


@pytest.mark.parametrize('body', [
    {}, {'choices': []}, completion({}, finish_reason='length'),
    {'choices':[{'finish_reason':'stop','message':{'content':'not JSON'}}]},
    completion({'concepts':[{'topic':'invented'}]}),
    completion({'concepts':[], 'unexpected':True}),
    {'choices':[{'finish_reason':'stop','message':{'refusal':'No','content':'{}'}}]},
])
def test_bad_json_schema_and_refusal(configured, body):
    with pytest.raises(HTTPException) as error:
        fake(lambda r: httpx.Response(200, json=body)).extract_concepts(PAGES)
    assert error.value.status_code == 502


@pytest.mark.parametrize('change', [dict(page=2), dict(excerpt='Gravity is invented content that is not in the source.'), dict(definition='invented definition with enough words'), dict(topic='Velocity')])
def test_ungrounded_concepts_rejected(configured, change):
    data = concept_data()
    data[0].update(change)
    concepts = fake(lambda r: httpx.Response(200, json=completion({'concepts':data}))).extract_concepts(PAGES)
    assert len(concepts) == 3
    assert not any(c['topic'] == 'Gravity' for c in concepts)


@pytest.mark.parametrize('change', [dict(correct=1), dict(page=2), dict(explanation='Unsupported explanatory claim.'), dict(excerpt='Invented supporting source excerpt.'), dict(prompt='Which definition does NOT belong to Gravity?'), dict(options=['a','b','c','d']), dict(options=['same']*4)])
def test_unsupported_questions_rejected(configured, change):
    concepts = MockAIProvider().extract_concepts(PAGES)
    data = question_data(concepts)
    data[0].update(change)
    data.append(data[1].copy())  # Duplicate must never appear twice.
    result = fake(lambda r: httpx.Response(200, json=completion({'questions':data}))).generate_quiz(concepts)
    assert len(result) == 3 and len({q['topic'] for q in result}) == 3
    assert all(q['topic'] != 'Gravity' for q in result)


def test_config_guards_and_limits(monkeypatch):
    monkeypatch.delenv('NEBIUS_API_KEY', raising=False)
    monkeypatch.delenv('NEBIUS_MODEL', raising=False)
    monkeypatch.setenv('NEBIUS_INFERENCE_ENABLED', 'false')
    def forbidden(request):
        pytest.fail('Configuration must block HTTP')
    with pytest.raises(HTTPException, match='NotConfigured'):
        fake(forbidden).extract_concepts(PAGES)


def test_explicit_prepare_cache_and_preservation(client, monkeypatch, configured):
    monkeypatch.setenv('AI_PROVIDER', 'nebius')
    calls = []
    def handle(request):
        calls.append(request)
        return httpx.Response(200, json=completion({'concepts':concept_data()} if len(calls) == 1 else {'questions':question_data(concept_data())}))
    monkeypatch.setattr('app.services.material.provider', lambda: fake(handle))
    # Use actual stored demo pages, matching the mocked evidence exactly.
    from app.models import SessionLocal, Document
    with SessionLocal() as db:
        db.add(Document(title='Offline fixture', text=PAGES[0], pages=PAGES, demo=False))
        db.commit()
    assert client.get('/api/documents/2/concepts').status_code == 409
    assert client.get('/api/documents/2/quiz-topics').status_code == 409
    assert calls == []
    assert client.post('/api/documents/2/ai/prepare').json() == {'concepts':4,'questions':4}
    assert len(client.get('/api/documents/2/concepts').json()) == 4
    quiz = client.post('/api/quizzes', json={'document_id':2,'count':4}).json()
    assert all(q['kind'] == 'nebius-extractive' and 'correct' not in q for q in quiz['questions'])
    answers = {q['id']: 0 for q in quiz['questions']}
    assert client.post(f"/api/quizzes/{quiz['id']}/submit", json={'answers':answers}).json()['score'] == 25
    assert client.post('/api/documents/2/ai/prepare').status_code == 200
    assert len(calls) == 2
    monkeypatch.setenv('AI_PROVIDER','mock')
    assert client.get(f"/api/quizzes/{quiz['id']}").json()['result']['score'] == 25
    assert client.get('/api/analytics').json()['completed'] == 1
    assert len(client.get('/api/documents').json()) == 2


def test_oversize_and_insufficient_concepts(configured):
    ai = fake(lambda r: pytest.fail('Must not send HTTP'))
    with pytest.raises(HTTPException) as error:
        ai.extract_concepts(['x'*60001])
    assert error.value.status_code == 422
    assert ai.generate_quiz([]) == []


def test_omitted_source_conflict_is_rejected(configured):
    pages = [PAGES[0] + '\nGravity is a completely different source definition.']
    ai = fake(lambda r: httpx.Response(200, json=completion({'concepts':concept_data()})))
    assert all(c['topic'] != 'Gravity' for c in ai.extract_concepts(pages))


def test_response_size_limit(configured):
    with pytest.raises(HTTPException, match='safety limit'):
        fake(lambda r: httpx.Response(200, content=b'x'*1_000_001)).extract_concepts(PAGES)


def test_settings_configuration_checks_never_run_inference(client, configured, monkeypatch):
    monkeypatch.setenv('AI_PROVIDER', 'nebius')
    assert client.get('/api/settings').json()['status'] == 'Configured (not live-verified)'
    assert client.get('/api/documents/1/concepts').status_code == 409
    monkeypatch.setenv('NEBIUS_INFERENCE_ENABLED','false')
    assert client.get('/api/settings').json()['status'] == 'NotConfigured'
    assert client.post('/api/documents/1/ai/prepare').status_code == 503


@pytest.mark.parametrize('change', [dict(options=['one','two','three']), dict(correct=True), dict(page='1'), dict(unexpected='value')])
def test_malformed_question_schema_rejected(configured, change):
    concepts = MockAIProvider().extract_concepts(PAGES)
    questions = question_data(concepts)
    questions[0].update(change)
    with pytest.raises(HTTPException) as error:
        fake(lambda r: httpx.Response(200, json=completion({'questions':questions}))).generate_quiz(concepts)
    assert error.value.status_code == 502


def test_failed_preparation_does_not_save_partial_cache(client, configured, monkeypatch):
    from app.models import SessionLocal, StudyMaterial
    from sqlalchemy import select
    monkeypatch.setenv('AI_PROVIDER','nebius')
    calls = []
    def handle(request):
        calls.append(request)
        return httpx.Response(200, json=completion({'concepts':concept_data()})) if len(calls) == 1 else httpx.Response(401)
    monkeypatch.setattr('app.services.material.provider', lambda: fake(handle))
    before_docs = client.get('/api/documents').json()
    before_analytics = client.get('/api/analytics').json()
    # Concepts must be backed by the actual document, not these physics fixtures.
    from app.models import Document
    with SessionLocal() as db:
        db.add(Document(title='Offline fixture', pages=PAGES, text=PAGES[0], demo=False))
        db.commit()
    assert client.post('/api/documents/2/ai/prepare').status_code == 503
    with SessionLocal() as db:
        assert db.scalars(select(StudyMaterial)).all() == []
    assert client.get('/api/documents/1/concepts').status_code == 409
    assert client.get('/api/documents').json()[1] == before_docs[0]
    assert client.get('/api/analytics').json()['completed'] == before_analytics['completed']


@pytest.mark.parametrize('setting,value', [('NEBIUS_BASE_URL','http://example.invalid/v1'), ('NEBIUS_BASE_URL','https://user:secret@example.invalid/v1'), ('NEBIUS_BASE_URL','https://example.invalid/v1?secret=x'), ('NEBIUS_TIMEOUT_SECONDS','nan'), ('NEBIUS_MAX_OUTPUT_TOKENS','0'), ('NEBIUS_MODEL','unverified')])
def test_invalid_configuration(configured, monkeypatch, setting, value):
    monkeypatch.setenv(setting,value)
    with pytest.raises(HTTPException, match='NotConfigured'):
        fake(lambda r: pytest.fail('Must not send HTTP')).extract_concepts(PAGES)
