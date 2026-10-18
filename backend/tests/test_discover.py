"""Fictional offline metadata fixtures only; never contact resource APIs."""
import copy
import time
import httpx
import pytest
from sqlalchemy import select
from app.models import ResourceCache, SessionLocal
from app.services.discover import DiscoverService, LookupFailure, text
from test_app import client, pdf_bytes


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    monkeypatch.setenv('DISCOVER_YOUTUBE_ENABLED', 'true')
    monkeypatch.setenv('DISCOVER_RESEARCH_ENABLED', 'true')
    monkeypatch.setenv('YOUTUBE_API_KEY', 'test-only-key')
    monkeypatch.delenv('CROSSREF_MAILTO', raising=False)
    monkeypatch.setattr('app.services.discover._crossref_next', 0)
    monkeypatch.setattr(httpx.HTTPTransport, 'handle_request', lambda *args, **kwargs: pytest.fail('Real HTTP is forbidden in tests'))


def service(handler):
    return DiscoverService(transport=httpx.MockTransport(handler))


def paper(title='Gravity in an offline fixture', suffix='fixture-a', **changes):
    return dict({'DOI':'10.9999/'+suffix, 'title':[title], 'type':'journal-article',
                 'author':[{'given':'Fixture','family':'Author'}], 'published':{'date-parts':[[2024]]},
                 'abstract':'<jats:p>Gravity is discussed in this fictional test abstract.</jats:p>'}, **changes)


def crossref(items):
    return {'status':'ok','message':{'items':items}}


def video(id='aaaaaaaaaaa', title='Gravity lecture fixture', views='42', **changes):
    return {'id':id, 'snippet':{'title':title, 'channelTitle':'Offline fixture channel',
                              'description':'Educational gravity tutorial', 'thumbnails':{'medium':{'url':f'https://i.ytimg.com/vi/{id}/mqdefault.jpg'}}, **changes},
            'statistics':{'viewCount':views}}


def test_youtube_search_metadata_ranking_and_deduplication():
    videos = [video(), video('bbbbbbbbbbb', views='100'), video('ccccccccccc', title='Advanced topic', views='100000'),
              video('ddddddddddd', title='Unrelated fixture', description='No topic overlap', views='9999999'), video()]
    calls = []
    def handle(request):
        calls.append(request)
        assert request.url.params['key'] == 'test-only-key'
        if request.url.path.endswith('/search'):
            assert request.url.params['type'] == 'video' and request.url.params['order'] == 'relevance'
            assert request.url.params['safeSearch'] == 'strict'
            return httpx.Response(200,json={'items':[{'id':{'videoId':v['id']}} for v in videos]})
        assert request.url.params['part'] == 'snippet,statistics'
        return httpx.Response(200,json={'items':videos})
    result = service(handle).youtube('Gravity')
    assert [v['id'] for v in result] == ['bbbbbbbbbbb','aaaaaaaaaaa','ccccccccccc']
    assert len(calls) == 2 and result[0]['view_count'] == 100
    assert result[0]['channel'] == 'Offline fixture channel'


def test_youtube_absent_views_and_unsafe_thumbnail_are_not_invented():
    def handle(request):
        if request.url.path.endswith('/search'):
            return httpx.Response(200,json={'items':[{'id':{'videoId':'aaaaaaaaaaa'}}]})
        return httpx.Response(200,json={'items':[video(views=None,thumbnails={'medium':{'url':'javascript:alert(1)'}})]})
    result = service(handle).youtube('Gravity')[0]
    assert result['view_count'] is None and result['thumbnail'] is None


def test_crossref_real_fields_only_and_no_invented_abstract():
    records = [paper(), paper(suffix='fixture-b',abstract=None), paper(suffix='fixture-c',type='posted-content'),
               paper(suffix='fixture-d',type='webpage'), paper(suffix='fixture-e',author=[])]
    def handle(request):
        assert str(request.url).startswith('https://api.crossref.org/works?')
        assert request.url.params['query.bibliographic'] == 'Gravity'
        assert request.headers['User-Agent'] == 'StudyForgeDiscover/1.0'
        assert 'mailto' not in request.url.params
        return httpx.Response(200,json=crossref(records))
    result = service(handle).research('Gravity')
    assert len(result) == 3 and result[0]['authors'] == ['Fixture Author']
    assert result[0]['year'] == 2024 and result[0]['doi'] == '10.9999/fixture-a'
    assert '<' not in result[0]['abstract'] and result[1]['abstract'] is None
    assert result[2]['resource_type'] == 'Preprint / posted content'


@pytest.mark.parametrize('change', [dict(DOI='javascript:bad'), dict(author=[]), dict(published={'date-parts':[['unknown']]}), dict(title=[]), dict(type=['journal-article']), dict(title=['Not related'],abstract=None)])
def test_incomplete_unsupported_or_irrelevant_papers_rejected(change):
    assert service(lambda r: httpx.Response(200,json=crossref([paper(**change)]))).research('Gravity') == []


def test_duplicates_and_group_authors():
    record = paper(author=[{'name':'Fictional test consortium'}])
    result = service(lambda r: httpx.Response(200,json=crossref([record,copy.deepcopy(record)]))).research('Gravity')
    assert len(result) == 1 and result[0]['authors'] == ['Fictional test consortium']


@pytest.mark.parametrize('method,body', [('youtube',{}),('youtube',{'items':{}}),('research',{}),('research',{'status':'ok','message':{'items':{}}})])
def test_malformed_service_envelopes(method,body):
    with pytest.raises(LookupFailure,match='malformed'):
        getattr(service(lambda r: httpx.Response(200,json=body)),method)('Gravity')


@pytest.mark.parametrize('status,word', [(400,'unavailable'),(401,'Access denied'),(403,'Access denied'),(429,'Rate limit'),(500,'unavailable'),(302,'unavailable')])
def test_errors_are_sanitized(status,word):
    with pytest.raises(LookupFailure) as error:
        service(lambda r: httpx.Response(status,text='test-only-key private server body')).youtube('Gravity')
    assert word in str(error.value) and 'test-only-key' not in str(error.value)


@pytest.mark.parametrize('exception', [httpx.ReadTimeout,httpx.ConnectError])
def test_timeouts_and_connections(exception):
    calls = []
    def handle(request):
        calls.append(request)
        raise exception('private details',request=request)
    with pytest.raises(LookupFailure):
        service(handle).research('Gravity')
    assert len(calls) == 1


def test_invalid_json_and_oversized_response():
    for content in (b'not JSON',b'[]',b'a'*2_000_001):
        with pytest.raises(LookupFailure):
            service(lambda r: httpx.Response(200,content=content)).youtube('Gravity')


def test_optional_keys_and_disabled_services_never_call_http(client,monkeypatch):
    monkeypatch.delenv('YOUTUBE_API_KEY',raising=False)
    monkeypatch.setenv('DISCOVER_RESEARCH_ENABLED','false')
    result = client.post('/api/discover/search',json={'document_id':1,'topic':'Overfitting'})
    assert result.status_code == 200
    data = result.json()
    assert data['youtube']['status'] == 'setup' and data['research']['status'] == 'disabled'
    assert not data['youtube']['items'] and not data['research']['items']
    assert 'search_query=Overfitting' in data['youtube']['search_url']


def test_demo_resource_mode_blocks_all_live_and_cached_results(client,monkeypatch):
    monkeypatch.setattr('app.routers.discover.DiscoverService',lambda:pytest.fail('Demo must not initialize an external client'))
    before = client.get('/api/analytics').json()
    data = client.post('/api/discover/search',json={'document_id':1,'topic':'Overfitting','demo':True}).json()
    assert data['youtube']['status'] == data['research']['status'] == 'disabled'
    assert data['youtube']['items'] == data['research']['items'] == []
    assert 'DEMO MODE' in data['research']['notice']
    assert data['research']['fetched_at'] is None
    assert client.get('/api/analytics').json() == before


def test_cache_empty_and_success_results_expire(client,monkeypatch):
    calls = []
    def handle(request):
        calls.append(request)
        return httpx.Response(200,json={'items':[]} if 'googleapis' in request.url.host else crossref([]))
    ai = service(handle)
    monkeypatch.setattr('app.routers.discover.DiscoverService',lambda:ai)
    body = {'document_id':1,'topic':'Overfitting'}
    first = client.post('/api/discover/search',json=body).json()
    assert first['youtube']['status'] == first['research']['status'] == 'live'
    second = client.post('/api/discover/search',json=body).json()
    assert second['youtube']['status'] == second['research']['status'] == 'cached'
    assert len(calls) == 2
    with SessionLocal() as db:
        cached = db.scalars(select(ResourceCache)).all()
        assert len(cached) == 2
        for row in cached: row.expires_at = time.time() - 1
        db.commit()
    monkeypatch.setattr('app.services.discover._crossref_next',0)
    client.post('/api/discover/search',json=body)
    assert len(calls) == 4


def test_failed_search_not_cached_and_service_failures_independent(client,monkeypatch):
    ai = service(lambda r: httpx.Response(403) if 'googleapis' in r.url.host else httpx.Response(200,json=crossref([])))
    monkeypatch.setattr('app.routers.discover.DiscoverService',lambda:ai)
    data = client.post('/api/discover/search',json={'document_id':1,'topic':'Overfitting'}).json()
    assert data['youtube']['status'] == 'unavailable' and data['research']['status'] == 'live'
    with SessionLocal() as db:
        assert [r.service for r in db.scalars(select(ResourceCache)).all()] == ['research']


def test_successful_paper_cache_is_typed_and_disabled_switch_hides_it(client,monkeypatch):
    monkeypatch.delenv('YOUTUBE_API_KEY',raising=False)
    calls = []
    def handle(request):
        calls.append(request)
        return httpx.Response(200,json=crossref([paper(title='Overfitting offline fixture',abstract=None)]))
    monkeypatch.setattr('app.routers.discover.DiscoverService',lambda:service(handle))
    body = {'document_id':1,'topic':'Overfitting'}
    first = client.post('/api/discover/search',json=body).json()
    assert first['research']['items'][0]['title'] == 'Overfitting offline fixture'
    assert first['research']['items'][0]['abstract'] is None
    second = client.post('/api/discover/search',json=body).json()
    assert second['research']['status'] == 'cached'
    assert second['research']['fetched_at'] == first['research']['fetched_at']
    assert len(calls) == 1
    monkeypatch.setenv('DISCOVER_RESEARCH_ENABLED','false')
    hidden = client.post('/api/discover/search',json=body).json()
    assert hidden['research']['status'] == 'disabled' and hidden['research']['items'] == []
    assert len(calls) == 1


def test_historical_topics_available_without_nebius_configuration(client,monkeypatch):
    quiz = client.post('/api/quizzes',json={'document_id':1,'count':1,'topics':['Overfitting']}).json()
    client.post(f"/api/quizzes/{quiz['id']}/submit",json={'answers':{quiz['questions'][0]['id']:0}})
    monkeypatch.setenv('AI_PROVIDER','nebius')
    monkeypatch.setenv('NEBIUS_INFERENCE_ENABLED','false')
    response = client.get('/api/discover/topics?document_id=1').json()
    assert response['topics'][0]['topic'] == 'Overfitting'
    assert 'NotConfigured' in response['notice']


def test_uploaded_pdf_topics_are_document_scoped_and_work_without_keys(client,monkeypatch):
    monkeypatch.delenv('YOUTUBE_API_KEY',raising=False)
    monkeypatch.setenv('DISCOVER_RESEARCH_ENABLED','false')
    response = client.post('/api/documents',files={'file':('physics.pdf',pdf_bytes(
        'Gravity is the attraction between bodies with mass.\nVelocity is the rate of change of displacement.'))})
    assert response.status_code == 201
    uploaded = response.json()
    assert not uploaded['demo']
    topics = client.get(f"/api/discover/topics?document_id={uploaded['id']}").json()['topics']
    assert {t['topic'] for t in topics} == {'Gravity','Velocity'}
    assert all(t['recent_accuracy'] is None and not t['weak'] for t in topics)
    result = client.post('/api/discover/search',json={'document_id':uploaded['id'],'topic':'Gravity'}).json()
    assert result['document_id'] == uploaded['id'] and result['youtube']['status'] == 'setup'
    assert client.post('/api/discover/search',json={'document_id':uploaded['id'],'topic':'Overfitting'}).status_code == 422


def test_topic_validation_priority_and_unchanged_scores(client):
    before = client.get('/api/analytics').json()
    concepts = client.get('/api/documents/1/concepts').json()
    definition = next(c['definition'] for c in concepts if c['topic'] == 'Overfitting')
    quiz = client.post('/api/quizzes',json={'document_id':1,'count':1,'topics':['Overfitting']}).json()
    question = quiz['questions'][0]
    wrong = (question['options'].index(definition) + 1) % len(question['options'])
    client.post(f"/api/quizzes/{quiz['id']}/submit",json={'answers':{question['id']:wrong}})
    snapshot = client.get('/api/analytics').json()
    topics = client.get('/api/discover/topics?document_id=1').json()['topics']
    performance = next(t for t in snapshot['topics'] if t['topic'] == 'Overfitting')
    chosen = next(t for t in topics if t['topic'] == 'Overfitting')
    assert chosen['weak'] == (performance['recent_accuracy'] < 70)
    assert 'lifetime answers' in chosen['reason']
    if chosen['weak']: assert topics[0]['topic'] == 'Overfitting'
    assert client.get('/api/analytics').json() == snapshot
    assert client.post('/api/discover/search',json={'document_id':1,'topic':'Invented topic'}).status_code == 422
    assert client.get('/api/discover/topics?document_id=999').status_code == 404
    assert client.post('/api/discover/search',json={'document_id':1,'topic':'x'*201}).status_code == 422
    assert before['completed'] == 0


def test_crossref_rate_headers_and_retry_after(monkeypatch):
    calls = []
    def handle(request):
        calls.append(request)
        return httpx.Response(200,json=crossref([]),headers={'x-rate-limit-limit':'1','x-rate-limit-interval':'5s'})
    ai = service(handle)
    ai.research('Gravity')
    with pytest.raises(LookupFailure,match='cooling down'): ai.research('Velocity')
    assert len(calls) == 1
    monkeypatch.setattr('app.services.discover._crossref_next',0)
    ai = service(lambda r: httpx.Response(429,headers={'Retry-After':'120'}))
    with pytest.raises(LookupFailure,match='120 seconds'): ai.research('Gravity')
    with pytest.raises(LookupFailure,match='cooling down'): ai.research('Gravity')


def test_optional_mailto_and_safe_plain_text(monkeypatch):
    monkeypatch.setenv('CROSSREF_MAILTO','')
    assert text('<script>bad()</script><jats:p>Actual &amp; source</jats:p>') == 'Actual & source'
    monkeypatch.setenv('CROSSREF_MAILTO','not an email')
    with pytest.raises(LookupFailure,match='invalid'): service(lambda r: pytest.fail('HTTP')).research('Gravity')
    monkeypatch.setenv('CROSSREF_MAILTO','fixture@example.invalid')
    def handle(request):
        assert request.url.params['mailto'] == 'fixture@example.invalid'
        return httpx.Response(200,json=crossref([]))
    assert service(handle).research('Gravity') == []
