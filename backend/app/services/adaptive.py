"""Performance stays document-specific; recent evidence can reflect recovery."""
from collections import defaultdict
from datetime import datetime, timezone
from .providers import normalized


def completion_key(quiz):
    value = (quiz.result or {}).get('completed_at') or quiz.created_at
    moment = datetime.fromisoformat(value)
    if moment.tzinfo is None:
        moment = moment.replace(tzinfo=timezone.utc)
    return moment.timestamp(), quiz.id


def performance(quizzes):
    topics = defaultdict(lambda: {'correct': 0, 'total': 0, 'recent': []})
    history = []
    for q in sorted(quizzes, key=completion_key):
        if not q.result:
            continue
        history.append(dict(id=q.id, score=q.result['score'], date=q.result.get('completed_at') or q.created_at,
                            document_id=q.document_id, schema_version=2 if getattr(q, 'questions', None) and q.questions[0].get('schema_version') == 2 else 1))
        for answer in q.result['details']:
            key = (q.document_id, normalized(answer['topic']))
            t = topics[key]
            t['topic'] = answer['topic']
            t['total'] += 1
            t['correct'] += int(answer['correct'])
            t['recent'].append(bool(answer['correct']))
    rows = []
    for (document_id, _), t in topics.items():
        recent = t['recent'][-5:]
        rows.append(dict(document_id=document_id, topic=t['topic'], correct=t['correct'], total=t['total'],
                         accuracy=100*t['correct']/t['total'], recent_accuracy=100*sum(recent)/len(recent),
                         recent_total=len(recent)))
    rows.sort(key=lambda x: (x['recent_accuracy'], -x['total'], x['topic'], x['document_id']))
    return rows, history
