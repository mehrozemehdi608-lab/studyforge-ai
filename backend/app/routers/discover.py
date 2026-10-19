from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select
from sqlalchemy.orm import Session
from ..models import Quiz, get_db
from ..discover_schemas import DiscoverRequest, DiscoverResponse, DiscoverTopics
from ..services.adaptive import performance
from ..services.providers import normalized
from ..services.material import material
from ..services.discover import DiscoverService, purge_expired, links
from .api import document
from ..hosting import public_preview
from ..services.public_demo import quizzes_query

router = APIRouter(prefix='/api/discover', tags=['Discover'])


def topic_choices(doc, db):
    rows, _ = performance(db.scalars(quizzes_query(db).where(Quiz.document_id == doc.id)).all())
    scores = {normalized(r['topic']): r for r in rows}
    notice = ''
    try:
        concepts = material(doc, db)[0]
    except HTTPException as error:
        if error.status_code not in (409, 503):
            raise
        concepts = []
        notice = error.detail + ' Previously attempted topics remain available.'
    names = {normalized(c['topic']): c['topic'] for c in concepts}
    names.update({key: row['topic'] for key, row in scores.items()})
    topics = []
    for key, topic in names.items():
        row = scores.get(key)
        weak = bool(row and row['recent_accuracy'] < 70)
        reason = (f"{row['recent_accuracy']:.0f}% across the last {row['recent_total']} answers; "
                  f"{row['total']-row['correct']} incorrect of {row['total']} lifetime answers. "
                  + ('Review this weak topic with another explanation.' if weak else 'Reinforce your understanding with another source.')) if row else 'No quiz answers yet for this topic. Explore a source to build your baseline.'
        topics.append(dict(topic=topic, reason=reason, weak=weak,
                           recent_accuracy=row['recent_accuracy'] if row else None))
    topics.sort(key=lambda t: (0 if t['weak'] else 1,
                              t['recent_accuracy'] if t['recent_accuracy'] is not None else 50,
                              -scores.get(normalized(t['topic']), {}).get('total', 0), t['topic']))
    return dict(document_id=doc.id, topics=topics, notice=notice)


@router.get('/topics', response_model=DiscoverTopics)
def topics(document_id: int = Query(gt=0), db: Session = Depends(get_db)):
    return topic_choices(document(db, document_id), db)


@router.post('/search', response_model=DiscoverResponse)
def search(body: DiscoverRequest, db: Session = Depends(get_db)):
    doc = document(db, body.document_id)
    choices = topic_choices(doc, db)['topics']
    chosen = next((t for t in choices if normalized(t['topic']) == normalized(body.topic)), None)
    if not chosen:
        raise HTTPException(422, 'Choose an extracted or previously attempted topic from this document.')
    if body.demo and not public_preview():
        fallback = links(chosen['topic'])
        def offline(name):
            return dict(items=[], status='disabled', notice='DEMO MODE: External API lookup is off. These are topic search links, not retrieved recommendations.', search_url=fallback[name], fetched_at=None)
        return dict(document_id=doc.id, topic=chosen['topic'], reason=chosen['reason'], youtube=offline('youtube'), research=offline('research'))
    purge_expired(db)
    service = DiscoverService()
    return dict(document_id=doc.id, topic=chosen['topic'], reason=chosen['reason'],
                youtube=(dict(items=[], status='setup', notice='Public demo uses YouTube search links; no API key or invented video metadata.', search_url=links(chosen['topic'])['youtube'], fetched_at=None) if public_preview() else service.section('youtube', chosen['topic'], db)),
                research=service.section('research', chosen['topic'], db))
