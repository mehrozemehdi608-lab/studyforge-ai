"""Regression tests use the isolated test database, never the user's workspace."""
from types import SimpleNamespace
from concurrent.futures import ThreadPoolExecutor
import pymupdf
import pytest
from test_app import client, pdf_bytes
from app.services.providers import MockAIProvider
from app.services.adaptive import performance


def take(client, document_id=1, topic='Supervised learning', correct=True):
    concepts = client.get(f'/api/documents/{document_id}/concepts').json()
    quiz = client.post('/api/quizzes',json={'document_id':document_id,'topics':[topic],'count':1}).json()
    question = quiz['questions'][0]
    definition = next(c['definition'] for c in concepts if c['topic'] == topic)
    expected = question['options'].index(definition)
    choice = expected if correct else (expected+1)%len(question['options'])
    result = client.post(f"/api/quizzes/{quiz['id']}/submit",json={'answers':{question['id']:choice}})
    assert result.status_code == 200
    assert result.json()['score'] == (100 if correct else 0)
    return quiz, result.json()


def test_heading_does_not_hide_later_definition():
    ai = MockAIProvider()
    concepts = ai.extract_concepts(['Gravity\nGravity is the attraction between bodies with mass.\nVelocity is the rate of change of displacement.'])
    gravity = next(c for c in concepts if c['topic'] == 'Gravity')
    assert gravity['definition'] == 'the attraction between bodies with mass.'
    assert len(ai.generate_quiz(concepts)) == 2


def test_conflicting_and_shared_definitions_are_not_quizzed():
    ai = MockAIProvider()
    concepts = ai.extract_concepts(['Gravity is the attraction between bodies with mass.\nGravity is a conflicting definition in these notes.\nVelocity is the rate of change of displacement.'])
    assert concepts[0]['ambiguous']
    assert ai.generate_quiz(concepts) == []
    shared = ai.extract_concepts(['Alpha is the same definition for multiple terms.\nBeta is the same definition for multiple terms.\nGamma is another definition with distinct words.'])
    assert ai.generate_quiz(shared) == []


def test_no_duplicate_questions_options_or_unsupported_evidence():
    ai = MockAIProvider()
    concepts = ai.extract_concepts(['Gravity is the attraction between bodies with mass.\ngravity is the attraction between bodies with mass.\nVelocity is the rate of change of displacement.'])
    questions = ai.generate_quiz(concepts + concepts)
    assert len(questions) == 2
    assert len({q['id'] for q in questions}) == 2
    for q in questions:
        assert len(set(q['options'])) == len(q['options']) >= 2
        assert q['options'][q['correct']] in q['explanation']
    assert ai.generate_quiz([dict(id='x',topic='Fake',definition='Unsupported invented definition',excerpt='Unrelated source',page=1)]) == []


def test_unstructured_notes_explain_reliable_quiz_requirement(client):
    response = client.post('/api/documents', files={'file':('headings.pdf',pdf_bytes('Lecture topic headings\nGravity and velocity\nReview the relevant chapters before the final exam.'))})
    id = response.json()['id']
    assert client.get(f'/api/documents/{id}/quiz-topics').json() == []
    error = client.post('/api/quizzes',json={'document_id':id})
    assert error.status_code == 422 and 'at least two distinct definitions' in error.json()['detail']


def test_repeated_attempts_recover_recent_performance(client):
    for _ in range(3): take(client,correct=False)
    before = client.get('/api/analytics').json()
    assert before['weak'] == 1
    assert before['topics'][0]['total'] == 3
    assert before['recommendations'][0]['document_id'] == 1
    for _ in range(4): take(client,correct=True)
    after = client.get('/api/analytics').json()
    topic = after['topics'][0]
    assert topic['correct'] == 4 and topic['total'] == 7
    assert topic['accuracy'] == pytest.approx(400/7)
    assert topic['recent_accuracy'] == 80 and topic['recent_total'] == 5
    assert after['weak'] == 0 and after['completed'] == 7
    assert 'last five answers' in after['recommendations'][0]['reason']


def test_same_topic_in_different_documents_is_not_merged(client):
    take(client,correct=True)
    uploaded = client.post('/api/documents',files={'file':('other.pdf',pdf_bytes('Supervised learning is a definition from this separate course.\nVelocity is the rate of change of displacement.'))}).json()
    take(client,document_id=uploaded['id'],correct=False)
    data = client.get('/api/analytics').json()
    assert len(data['topics']) == 2
    assert {t['document_id'] for t in data['topics']} == {1,uploaded['id']}
    assert data['recommendations'][0]['document_id'] == uploaded['id']
    assert data['recommendations'][0]['document_title'] == 'other.pdf'


def test_demo_reset_preserves_uploaded_documents_and_results(client):
    take(client)
    uploaded = client.post('/api/documents',files={'file':('my-notes.pdf',pdf_bytes('Gravity is the attraction between bodies with mass.\nVelocity is the rate of change of displacement.'))}).json()
    quiz, result = take(client,document_id=uploaded['id'],topic='Gravity')
    docs_before = client.get('/api/documents').json()
    assert client.post('/api/demo/reset',json={'confirm':False}).status_code == 422
    assert client.get('/api/analytics').json()['completed'] == 2
    assert client.post('/api/demo/reset',json={'confirm':True}).json() == {'reset_quizzes':1}
    assert client.get('/api/documents').json() == docs_before
    assert client.get(f"/api/quizzes/{quiz['id']}").json()['result'] == result
    assert client.get('/api/analytics').json()['completed'] == 1
    assert client.post('/api/demo/reset',json={'confirm':True}).json() == {'reset_quizzes':0}


@pytest.mark.parametrize('choice',[True,False,'0',0.5,-1,999])
def test_answer_indices_are_strict_and_within_bounds(client,choice):
    q=client.post('/api/quizzes',json={'document_id':1,'count':1}).json()
    result=client.post(f"/api/quizzes/{q['id']}/submit",json={'answers':{q['questions'][0]['id']:choice}})
    assert result.status_code == 422
    assert client.get('/api/analytics').json()['completed'] == 0


def test_review_and_changed_resubmission_do_not_change_progress(client):
    quiz,result=take(client,correct=False)
    review=client.get(f"/api/quizzes/{quiz['id']}").json()
    assert review['result'] == result
    assert all('correct' not in q and 'explanation' not in q for q in review['questions'])
    q=quiz['questions'][0]
    client.post(f"/api/quizzes/{quiz['id']}/submit",json={'answers':{q['id']:0}})
    assert client.get('/api/analytics').json()['topics'][0]['total'] == 1
    assert client.get(f"/api/quizzes/{quiz['id']}").json()['result'] == result


def test_concurrent_submissions_score_only_once(client):
    quiz=client.post('/api/quizzes',json={'document_id':1,'count':1}).json()
    q=quiz['questions'][0]
    def submit(index):
        return client.post(f"/api/quizzes/{quiz['id']}/submit",json={'answers':{q['id']:index}}).json()
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(submit,[0,1]))
    assert results[0] == results[1]
    assert client.get('/api/analytics').json()['topics'][0]['total'] == 1


def test_lifetime_accuracy_is_not_rounded_before_calculation():
    quizzes=[SimpleNamespace(id=i,document_id=1,created_at='2026-10-17',result={'score':100 if i<16 else 0,'details':[{'topic':'T','correct':i<16}]}) for i in range(23)]
    topics,_=performance(quizzes)
    assert topics[0]['accuracy'] == pytest.approx(1600/23)
    assert topics[0]['accuracy'] < 70


def test_encrypted_and_over_page_limit_pdfs_are_rejected(client):
    with pymupdf.open() as pdf:
        pdf.new_page()
        encrypted=pdf.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256,owner_pw='owner',user_pw='reader')
        assert client.post('/api/documents',files={'file':('locked.pdf',encrypted)}).status_code == 422
        for _ in range(200):pdf.new_page()
        response=client.post('/api/documents',files={'file':('long.pdf',pdf.tobytes())})
        assert response.status_code == 422 and '200 page' in response.json()['detail']

def test_recent_evidence_follows_completion_not_creation_order():
    quizzes=[]
    for i in range(1,7):
        correct = i != 1
        quizzes.append(SimpleNamespace(id=i,document_id=1,created_at=f'2026-10-17T00:00:0{i}+00:00',result={'score':100 if correct else 0,'completed_at':f'2026-10-17T0{1 if i == 1 else 0}:01:0{i}+00:00','details':[{'topic':'Gravity','correct':correct}]}))
    topics,history=performance(quizzes)
    assert topics[0]['recent_accuracy'] == 80
    assert history[-1]['id'] == 1

def test_reset_does_not_reuse_old_quiz_links(client):
    old,_=take(client)
    assert client.post('/api/demo/reset',json={'confirm':True}).status_code == 200
    assert client.get(f"/api/quizzes/{old['id']}").status_code == 410
    assert client.post(f"/api/quizzes/{old['id']}/submit",json={'answers':{old['questions'][0]['id']:0}}).status_code == 410
    new,_=take(client)
    assert new['id'] > old['id']
