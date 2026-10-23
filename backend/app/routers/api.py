from datetime import datetime, timezone
from pathlib import Path
from fastapi import APIRouter, Depends, HTTPException, UploadFile
from sqlalchemy import select, update, or_, JSON
from sqlalchemy.orm import Session
import asyncio
from ..services.pdf import extract, bounded_extract
from ..services.pdf_core import PUBLIC_MAX_PDF_BYTES
from ..services.public_demo import documents_query, quizzes_query, register, capacity
from ..models import Document, Quiz, get_db
from ..schemas import DocumentOut, Concept, QuizRequest, QuizOut, AnswerRequest, ResultOut, AnalyticsOut, SettingsOut, ResetRequest, ResetOut, QuizReviewOut
from ..services.providers import provider
from ..services.material import material
from ..services.adaptive import performance
from ..services.quiz_grading import require_legacy
from ..hosting import public_preview
router = APIRouter(prefix='/api')

async def extract_public_pdf(data):
    # Keep the database admission lease until a cancelled request's parser exits.
    # The supervised worker has its own hard timeout and cleanup.
    worker = asyncio.create_task(asyncio.to_thread(bounded_extract, data))
    try:
        return await asyncio.shield(worker)
    except asyncio.CancelledError:
        try:
            await worker
        except Exception:
            pass
        raise

def document(db, id):
    row = db.scalar(documents_query(db).where(Document.id == id))
    if not row: raise HTTPException(404, 'Document not found')
    return row
@router.get('/health')
def health(): return {'status': 'ok'}
@router.get('/settings', response_model=SettingsOut)
def settings():
    import os
    name = os.getenv('AI_PROVIDER', 'mock').strip().upper()
    status = 'Ready'
    description = 'Deterministic text rules and source-grounded quizzes. No language model or network calls.'
    if name != 'MOCK':
        try:
            ai = provider()
            ai.check_configuration()
            status = 'Configured (not live-verified)'
            description = 'NEBIUS inference is enabled. Explicit preparation sends document text to the configured model; page loads use locally cached, validated material.'
        except HTTPException as error:
            status = 'NotConfigured'
            description = error.detail
    return {'public_demo': public_preview(), 'provider': name, 'status': status, 'description': description, 'future_provider': 'NEBIUS / NVIDIA Nemotron — configurable; no silent fallback'}
@router.get('/documents', response_model=list[DocumentOut])
def documents(db: Session = Depends(get_db)):
    return db.scalars(documents_query(db).order_by(Document.id.desc())).all()
@router.post('/documents', response_model=DocumentOut, status_code=201)
async def upload(file: UploadFile, db: Session = Depends(get_db)):
    if not file.filename or not file.filename.lower().endswith('.pdf'):
        raise HTTPException(415, 'Choose a PDF file (.pdf).')
    maximum = PUBLIC_MAX_PDF_BYTES if public_preview() else 10 * 1024 * 1024
    data = await file.read(maximum + 1)
    await file.close()
    if len(data) > maximum:
        raise HTTPException(413, f'PDF exceeds the {maximum // (1024*1024)} MB limit.')
    capacity(db, 'document')
    pages = await extract_public_pdf(data) if public_preview() else extract(data)
    text = '\n\n'.join(pages)
    row = Document(title=Path(file.filename.replace('\\', '/')).name[:200], text=text, pages=pages, demo=False)
    db.add(row); register(db, 'document', row); db.commit(); db.refresh(row)
    return row
@router.get('/documents/{id}/concepts', response_model=list[Concept])
def concepts(id: int, db: Session = Depends(get_db)):
    return material(document(db, id), db)[0]

@router.post('/documents/{id}/ai/prepare')
def prepare_material(id: int, db: Session = Depends(get_db)) -> dict[str, int]:
    concepts, questions = material(document(db, id), db, prepare=True)
    return {'concepts': len(concepts), 'questions': len(questions)}
@router.get('/documents/{id}/quiz-topics')
def quiz_topics(id: int, db: Session = Depends(get_db)) -> list[str]:
    doc = document(db, id)
    return [q['topic'] for q in material(doc, db)[1]]

@router.post('/quizzes', response_model=QuizOut, status_code=201)
def create_quiz(body: QuizRequest, db: Session = Depends(get_db)):
    capacity(db, 'quiz')
    doc = document(db, body.document_id)
    candidates = list(material(doc, db)[1])
    if body.topics: candidates = [q for q in candidates if q['topic'] in body.topics]
    rows, _ = performance(db.scalars(quizzes_query(db).where(Quiz.document_id == doc.id)).all())
    accuracy = {r['topic']: r['recent_accuracy'] for r in rows}
    candidates.sort(key=lambda q: (accuracy.get(q['topic'], 50), q['topic']))
    if not candidates: raise HTTPException(422, 'Not enough explicit definitions to create reliable questions for the selected topics. MOCK requires at least two distinct definitions; NEBIUS requires four validated definitions. Review the source or change topics.')
    quiz = Quiz(document_id=doc.id, questions=candidates[:body.count], created_at=datetime.now(timezone.utc).isoformat())
    db.add(quiz); register(db, 'quiz', quiz); db.commit(); db.refresh(quiz)
    return quiz
@router.post('/quizzes/{id}/submit', response_model=ResultOut)
def submit(id: int, body: AnswerRequest, db: Session = Depends(get_db)):
    quiz = db.scalar(quizzes_query(db).where(Quiz.id == id))
    if not quiz: raise HTTPException(404, 'Quiz not found')
    if not quiz.questions:
        raise HTTPException(410, 'This demo quiz was reset. Start a new practice session.')
    require_legacy(quiz.questions)
    if quiz.result: return quiz.result
    if set(body.answers) != {q['id'] for q in quiz.questions}: raise HTTPException(422, 'Answer every question before submitting.')
    details = []
    for q in quiz.questions:
        answer = body.answers[q['id']]
        if answer < 0 or answer >= len(q['options']): raise HTTPException(422, 'Invalid answer option')
        details.append(dict(topic=q['topic'], correct=answer == q['correct'], selected=q['options'][answer], expected=q['options'][q['correct']], explanation=q['explanation'], page=q['page']))
    result = dict(score=round(100 * sum(d['correct'] for d in details)/len(details)), details=details, completed_at=datetime.now(timezone.utc).isoformat())
    # Compare-and-set prevents two concurrent submissions overwriting each other.
    db.execute(update(Quiz).where(Quiz.id == id, Quiz.questions != [], or_(Quiz.result.is_(None), Quiz.result == JSON.NULL)).values(result=result))
    db.commit()
    db.expire_all()
    saved = db.get(Quiz, id)
    if not saved:
        raise HTTPException(404, "This quiz was reset. Start a new practice session.")
    if not saved.questions:
        raise HTTPException(410, "This demo quiz was reset. Start a new practice session.")
    return saved.result
@router.get('/quizzes/{id}', response_model=QuizReviewOut)
def review_quiz(id: int, db: Session = Depends(get_db)):
    quiz = db.scalar(quizzes_query(db).where(Quiz.id == id))
    if not quiz:
        raise HTTPException(404, 'Quiz not found')
    if not quiz.questions:
        raise HTTPException(410, 'This demo quiz was reset. Start a new practice session.')
    require_legacy(quiz.questions)
    return quiz

@router.post('/demo/reset', response_model=ResetOut)
def reset_demo(body: ResetRequest, db: Session = Depends(get_db)):
    if not body.confirm:
        raise HTTPException(422, 'Confirm resetting demo quiz progress. Uploaded documents and their results are preserved.')
    # Retain an empty retired session so SQLite cannot reuse its ID for a new
    # quiz. Stale browser links must never open or submit a different quiz.
    result = db.execute(update(Quiz).where(
        Quiz.document_id.in_(select(Document.id).where(Document.demo == True)),
        Quiz.questions != [],
        Quiz.id.in_(quizzes_query(db).with_only_columns(Quiz.id))
    ).values(questions=[], result=None))
    db.commit()
    return {'reset_quizzes': result.rowcount}

@router.get('/analytics', response_model=AnalyticsOut)
def analytics(db: Session = Depends(get_db)):
    topics, history = performance(db.scalars(quizzes_query(db).order_by(Quiz.id)).all())
    docs = db.scalars(documents_query(db)).all()
    titles = {d.id: d.title for d in docs}
    for topic in topics:
        topic['document_title'] = titles.get(topic['document_id'], 'Unknown document')
    weak = [t for t in topics if t['recent_accuracy'] < 70]
    recommendations = [dict(document_id=t['document_id'], document_title=t['document_title'], topic=t['topic'],
        reason=f"{t['recent_accuracy']:.0f}% accuracy across the last {t['recent_total']} answers; {t['total']-t['correct']} incorrect of {t['total']} lifetime answers ({t['accuracy']:.1f}%). Review the source, then retry.") for t in weak]
    if not recommendations:
        recommendations = [dict(topic='Build your baseline' if not history else 'Keep building your understanding',
            reason='Take a quiz to discover which concepts need more practice.' if not history else 'All attempted topics are at least 70% across their last five answers. Explore untested concepts or reinforce your knowledge.')]
    return dict(documents=len(docs), completed=len(history), average=round(sum(h['score'] for h in history)/len(history)) if history else 0,
                weak=len(weak), topics=topics, history=history, recommendations=recommendations)
