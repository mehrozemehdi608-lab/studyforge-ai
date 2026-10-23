"""Synthetic notes and isolated test DB only. No external inference."""
from concurrent.futures import ThreadPoolExecutor
from copy import deepcopy

import pytest
from fastapi.testclient import TestClient

from test_app import client, pdf_bytes
from test_public_demo import visitors
from test_auth import google, login, ORIGIN
from app.main import app
from app.models import Quiz, SessionLocal
from app.quiz_contracts import AdvancedAnswers, AdvancedRequest
from app.services.local_quiz import bank, lists, select_questions
from app.services.quiz_grading import validate_snapshot, grade

NOTES = '''Gravity is the attraction between bodies with mass.
Velocity is the rate of change of displacement.
Acceleration is the rate of change of velocity.
Force is the interaction that changes an object's motion.
Energy is the capacity to perform mechanical work.
Momentum is the product of mass and velocity.
Vector examples includes: velocity; acceleration; force.
Scalar examples includes: energy; mass; temperature.
Review pair contains: gravity; velocity.
'''


def upload(c, text=NOTES):
    response = c.post('/api/documents', files={'file': ('fixture.pdf', pdf_bytes(text))})
    assert response.status_code == 201, response.text
    return response.json()['id']


def create(c, did, **settings):
    return c.post('/api/v2/quizzes', json=dict(document_id=did, count=5, **settings))


def answers(qid, wrong=False):
    with SessionLocal() as db:
        questions = db.get(Quiz, qid).questions
    result = {}
    for q in questions:
        t = q['question_type']
        if t == 'true_false':
            value = dict(value=not q['correct_answer'] if wrong else q['correct_answer'])
        elif t == 'single_select':
            value = dict(option_id=next(o['id'] for o in q['options'] if o['id'] != q['correct_option_id']) if wrong else q['correct_option_id'])
        else:
            value = dict(option_ids=q['correct_option_ids'][:1] if wrong else q['correct_option_ids'][::-1])
        result[q['id']] = dict(question_type=t, **value)
    return dict(schema_version=2, answers=result)


@pytest.mark.parametrize('difficulty,types', [
    ('easy', ['single_select']), ('medium', ['single_select']),
    ('easy', ['true_false']), ('medium', ['true_false']), ('hard', ['true_false']),
    ('medium', ['multi_select']), ('hard', ['multi_select']), ('hard', ['single_select'])])
def test_generation_grading_source_and_privacy(client, difficulty, types):
    did = upload(client)
    response = create(client, did, difficulty=difficulty, question_types=types)
    assert response.status_code == 201, response.text
    quiz = response.json()
    assert quiz['schema_version'] == 2
    for q in quiz['questions']:
        assert q['difficulty'] == difficulty and q['question_type'] in types
        assert not {'correct_option_id', 'correct_option_ids', 'correct_answer', 'explanation', 'fact_id'} & q.keys()
    with SessionLocal() as db:
        saved = db.get(Quiz, quiz['id'])
        snapshot = deepcopy(saved.questions)
    for q in snapshot:
        assert q['explanation'] in NOTES
    assert len({q['fact_id'] for q in snapshot}) == len(snapshot)
    # Legacy endpoint must not process or expose advanced snapshots.
    assert client.get(f'/api/quizzes/{quiz["id"]}').status_code == 409
    assert client.post(f'/api/quizzes/{quiz["id"]}/submit', json={'answers': {q['id']: 0 for q in snapshot}}).status_code == 409
    result = client.post(f'/api/v2/quizzes/{quiz["id"]}/submit', json=answers(quiz['id'])).json()
    assert result['score'] == 100 and all(d['correct'] for d in result['details'])
    repeat = client.post(f'/api/v2/quizzes/{quiz["id"]}/submit', json=answers(quiz['id'], wrong=True))
    assert repeat.json() == result
    analytics = client.get('/api/analytics').json()
    assert analytics['completed'] == 1
    assert sum(t['total'] for t in analytics['topics']) == len(snapshot)
    assert client.get(f'/api/v2/quizzes/{quiz["id"]}').json()['result'] == result
    with SessionLocal() as db:
        assert db.get(Quiz, quiz['id']).questions == snapshot


def test_legacy_adapter_preserves_history_and_scores(client):
    q = client.post('/api/quizzes', json={'document_id': 1, 'count': 3}).json()
    with SessionLocal() as db:
        before = deepcopy(db.get(Quiz, q['id']).questions)
    result = client.post(f'/api/quizzes/{q["id"]}/submit', json={'answers': {x['id']: 0 for x in q['questions']}}).json()
    analytics = client.get('/api/analytics').json()
    adapted = client.get(f'/api/v2/quizzes/{q["id"]}').json()
    assert adapted['result']['score'] == result['score']
    assert all(x['difficulty'] == 'unrated' for x in adapted['questions'])
    assert client.get(f'/api/quizzes/{q["id"]}').json()['result'] == result
    with SessionLocal() as db:
        assert db.get(Quiz, q['id']).questions == before
        assert db.get(Quiz, q['id']).result == result
    assert client.get('/api/analytics').json() == analytics


def test_unfinished_legacy_can_submit_through_adapter(client):
    q = client.post('/api/quizzes', json={'document_id': 1, 'count': 1}).json()
    adapted = client.get(f'/api/v2/quizzes/{q["id"]}').json()
    question = adapted['questions'][0]
    response = client.post(f'/api/v2/quizzes/{q["id"]}/submit', json=dict(schema_version=2,
        answers={question['id']: dict(question_type='single_select', option_id='0')}))
    assert response.status_code == 200
    assert client.get(f'/api/quizzes/{q["id"]}').json()['result']['score'] == response.json()['score']


@pytest.mark.parametrize('mutation', [
    'missing', 'unknown_question', 'unknown_option', 'wrong_type', 'boolean_int',
    'boolean_string', 'duplicate', 'empty', 'extra', 'numeric_option', 'bad_version'])
def test_invalid_answers_do_not_write_results(client, mutation):
    did = upload(client)
    t = 'true_false' if mutation.startswith('boolean') else 'multi_select' if mutation in ('duplicate', 'empty') else 'single_select'
    q = create(client, did, question_types=[t], difficulty='hard' if t == 'multi_select' else 'easy').json()
    body = answers(q['id'])
    key = next(iter(body['answers']))
    if mutation == 'missing': body['answers'] = {}
    elif mutation == 'unknown_question': body['answers']['unknown'] = body['answers'].pop(key)
    elif mutation == 'unknown_option': body['answers'][key]['option_id'] = 'unknown'
    elif mutation == 'wrong_type': body['answers'][key] = dict(question_type='true_false', value=True)
    elif mutation == 'boolean_int': body['answers'][key]['value'] = 1
    elif mutation == 'boolean_string': body['answers'][key]['value'] = 'true'
    elif mutation == 'duplicate': body['answers'][key]['option_ids'] *= 2
    elif mutation == 'empty': body['answers'][key]['option_ids'] = []
    elif mutation == 'extra': body['answers'][key]['correct'] = True
    elif mutation == 'numeric_option': body['answers'][key]['option_id'] = 0
    elif mutation == 'bad_version': body['schema_version'] = 2.0
    response = client.post(f'/api/v2/quizzes/{q["id"]}/submit', json=body)
    assert response.status_code == 422, response.text
    assert client.get('/api/analytics').json()['completed'] == 0


def test_multiple_answer_exact_set_no_partial_credit(client):
    did = upload(client)
    q = create(client, did, question_types=['multi_select'], difficulty='hard').json()
    response = client.post(f'/api/v2/quizzes/{q["id"]}/submit', json=answers(q['id'], wrong=True))
    assert response.json()['score'] == 0
    assert all(not x['correct'] for x in response.json()['details'])
    analytics = client.get('/api/analytics').json()
    assert analytics['weak'] == len(q['questions'])
    assert all(t['total'] == 1 for t in analytics['topics'])


def test_concurrent_submissions_are_immutable(client):
    q = create(client, upload(client)).json()
    bodies = [answers(q['id']), answers(q['id'], wrong=True)]
    with ThreadPoolExecutor(2) as pool:
        responses = list(pool.map(lambda body: client.post(f'/api/v2/quizzes/{q["id"]}/submit', json=body), bodies))
    assert all(r.status_code == 200 for r in responses)
    assert responses[0].json() == responses[1].json()
    assert client.get('/api/analytics').json()['completed'] == 1


def test_ambiguity_insufficient_evidence_and_bounded_list_parsing(client):
    text = 'Gravity is the attraction between bodies with mass.\nGravity is a conflicting statement in this source.\n'
    assert bank([text]) == []
    assert lists(['Items includes: one; one.']) == []
    assert lists(['Items includes: one; two.\nItems includes: two; three.']) == []
    did = upload(client, 'Only a topic heading\nNo explicit definitions or lists available here.')
    response = create(client, did)
    assert response.status_code == 422 and 'No reliable questions' in response.json()['detail']
    assert client.get('/api/analytics').json()['completed'] == 0


def test_dedup_recent_avoidance_and_diversity(client):
    assert bank([NOTES]) == bank([NOTES])
    candidates = bank([NOTES, NOTES])
    # Identical repeated pages must not create repeated concepts/list topics.
    assert len({q['id'] for q in candidates}) == len(candidates)
    did = upload(client)
    first = client.post('/api/v2/quizzes', json={'document_id': did, 'count': 1}).json()
    second = client.post('/api/v2/quizzes', json={'document_id': did, 'count': 1}).json()
    assert first['questions'][0]['topic'] != second['questions'][0]['topic']
    mixed = create(client, did, question_types=['single_select', 'true_false']).json()
    assert len({q['question_type'] for q in mixed['questions']}) == 2
    assert len({q['topic'] for q in mixed['questions']}) == len(mixed['questions'])


def test_recent_legacy_evidence_is_avoided(client):
    did = upload(client)
    old = client.post('/api/quizzes', json=dict(document_id=did, topics=['Gravity'], count=1))
    assert old.status_code == 201
    advanced = client.post('/api/v2/quizzes', json=dict(document_id=did, count=1)).json()
    assert advanced['questions'][0]['topic'] != 'Gravity'


def test_invalid_stored_keys_fail_closed_without_leaking(client):
    q = create(client, upload(client)).json()
    with SessionLocal() as db:
        row = db.get(Quiz, q['id'])
        snapshot = deepcopy(row.questions)
        snapshot[0]['correct_option_id'] = 'PRIVATE_INVALID_KEY'
        row.questions = snapshot
        db.commit()
    response = client.get(f'/api/v2/quizzes/{q["id"]}')
    assert response.status_code == 409 and 'PRIVATE_INVALID_KEY' not in response.text


def test_visitor_isolation_reset_and_document_access(visitors):
    a, b = visitors
    did = upload(a)
    q = create(a, did).json()
    body = answers(q['id'])
    assert b.get(f'/api/v2/quizzes/{q["id"]}').status_code == 404
    assert b.post(f'/api/v2/quizzes/{q["id"]}/submit', json=body).status_code == 404
    assert create(b, did).status_code == 404
    assert b.get(f'/api/v2/quizzes/topics/{did}').status_code == 404
    assert a.post(f'/api/v2/quizzes/{q["id"]}/submit', json=body).status_code == 200
    assert b.get('/api/analytics').json()['completed'] == 0
    sample = create(a, 1).json()
    assert b.post('/api/demo/reset', json={'confirm': True}).status_code == 200
    assert a.get(f'/api/v2/quizzes/{sample["id"]}').status_code == 200
    assert a.post('/api/demo/reset', json={'confirm': True}).status_code == 200
    assert a.get(f'/api/v2/quizzes/{sample["id"]}').status_code == 410
    assert a.get(f'/api/v2/quizzes/{q["id"]}').json()['result']['score'] == 100


def test_google_account_isolation_and_csrf(google):
    a = google['client']
    login(google)
    did = upload(a)
    q = create(a, did).json()
    body = answers(q['id'])
    with TestClient(app, base_url=ORIGIN) as b:
        google['subject'] = 'second-student'
        login(google, b)
        assert create(b, did).status_code == 404
        assert b.get(f'/api/v2/quizzes/{q["id"]}').status_code == 404
        assert b.post(f'/api/v2/quizzes/{q["id"]}/submit', json=body).status_code == 404
        assert b.get('/api/analytics').json()['completed'] == 0
    csrf = a.headers.pop('X-CSRF-Token')
    assert a.post(f'/api/v2/quizzes/{q["id"]}/submit', json=body).status_code == 403
    a.headers['X-CSRF-Token'] = csrf
    assert a.post(f'/api/v2/quizzes/{q["id"]}/submit', json=body).status_code == 200


@pytest.mark.parametrize('change', ['duplicate_question', 'duplicate_option', 'shared_text', 'unknown_type', 'missing_version', 'bad_page', 'bool_key', 'all_multi_keys'])
def test_stored_snapshot_validation(change):
    snapshots = bank([NOTES])
    q = deepcopy(next(x for x in snapshots if x['question_type'] == ('multi_select' if change == 'all_multi_keys' else 'true_false' if change == 'bool_key' else 'single_select')))
    rows = [q]
    if change == 'duplicate_question': rows.append(q)
    elif change == 'duplicate_option': q['options'][1]['id'] = q['options'][0]['id']
    elif change == 'shared_text': q['options'][1]['text'] = q['options'][0]['text'].upper()
    elif change == 'unknown_type': q['question_type'] = 'free_text'
    elif change == 'missing_version': del q['schema_version']
    elif change == 'bad_page': q['page'] = True
    elif change == 'bool_key': q['correct_answer'] = 1
    elif change == 'all_multi_keys': q['correct_option_ids'] = [x['id'] for x in q['options']]
    from fastapi import HTTPException
    with pytest.raises(HTTPException) as error:
        validate_snapshot(rows)
    assert error.value.status_code == 409


def test_option_permutation_does_not_change_grading():
    q = next(x for x in bank([NOTES]) if x['question_type'] == 'single_select')
    body = AdvancedAnswers.model_validate(dict(schema_version=2, answers={q['id']: dict(question_type='single_select', option_id=q['correct_option_id'])}))
    assert grade(validate_snapshot([q]), body)['score'] == 100
    q['options'].reverse()
    assert grade(validate_snapshot([q]), body)['score'] == 100


def test_wrong_superset_is_not_partially_correct():
    q = next(x for x in bank([NOTES]) if x['question_type'] == 'multi_select')
    body = AdvancedAnswers.model_validate(dict(schema_version=2, answers={q['id']: dict(question_type='multi_select', option_ids=[o['id'] for o in q['options']])}))
    assert grade(validate_snapshot([q]), body)['score'] == 0


def test_single_explicit_definition_supports_boolean_without_invented_distractors():
    questions = bank(['Gravity is the attraction between bodies with mass.'])
    assert questions and {q['question_type'] for q in questions} == {'true_false'}
    assert {q['correct_answer'] for q in questions} == {True, False}
    for q in questions:
        assert q['correct_answer'] or 'NOT true' in q['prompt']


def test_lists_with_continued_invalid_bullets_are_not_truncated():
    assert lists(['Examples includes:\n- first\n- second\n- ' + 'x' * 121]) == []
    assert lists(['Examples includes: ' + '; '.join(str(i) for i in range(9))]) == []
    facts = lists(['Examples consists of:\n- first\n- second\nNext heading'])
    assert facts[0]['items'] == ['first', 'second']
    assert facts[0]['excerpt'] == 'Examples consists of:\n- first\n- second'


@pytest.mark.parametrize('settings', [dict(difficulty='expert'), dict(question_types=[]), dict(question_types=['single_select', 'single_select']), dict(count=21), dict(count=True)])
def test_invalid_generation_settings_rejected(client, settings):
    response = client.post('/api/v2/quizzes', json=dict(document_id=1, **settings))
    assert response.status_code == 422


def test_filtering_shortfall_and_weak_topic_priority():
    candidates = bank([NOTES])
    req = AdvancedRequest(document_id=1, difficulty='medium', question_types=['single_select'], topics=['Gravity'], count=20)
    selected, notice = select_questions(candidates, req, [], [])
    assert len(selected) == 1 and selected[0]['rule_id'] == 'term-pair'
    assert 'Only 1' in notice
    req = AdvancedRequest(document_id=1, count=1)
    selected, _ = select_questions(candidates, req, [], [dict(topic='Gravity', recent_accuracy=0)])
    assert selected[0]['topic'] == 'Gravity'
    req = AdvancedRequest(document_id=1, count=5, question_types=['true_false'])
    selected, _ = select_questions(candidates, req, [], [])
    assert {q['correct_answer'] for q in selected} == {True, False}


def test_mixed_history_and_recovery_keep_legacy_results_unchanged(client):
    old = client.post('/api/quizzes', json=dict(document_id=1, count=1, topics=['Supervised learning'])).json()
    old_result = client.post(f'/api/quizzes/{old["id"]}/submit', json={'answers': {old['questions'][0]['id']: 0}}).json()
    request = dict(topics=['Supervised learning'], question_types=['single_select'])
    for correct in [False, False, True, True, True, True]:
        q = create(client, 1, **request).json()
        assert len(q['questions']) == 1
        assert client.post(f'/api/v2/quizzes/{q["id"]}/submit', json=answers(q['id'], wrong=not correct)).status_code == 200
    analytics = client.get('/api/analytics').json()
    assert analytics['completed'] == 7
    assert analytics['topics'][0]['recent_accuracy'] == 80
    assert analytics['topics'][0]['total'] == 7 and analytics['weak'] == 0
    assert {h['schema_version'] for h in analytics['history']} == {1, 2}
    assert client.get(f'/api/quizzes/{old["id"]}').json()['result'] == old_result
