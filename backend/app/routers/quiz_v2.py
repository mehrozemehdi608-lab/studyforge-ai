"""Local generation and typed grading. Clients never author private snapshots."""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from ..models import Document, Quiz, get_db
from ..quiz_contracts import AdvancedAnswers, AdvancedQuizOut, AdvancedResult, AdvancedRequest
from ..services.public_demo import quizzes_query, documents_query, capacity, register
from ..services.quiz_grading import grade, public_questions, save_once, validate_snapshot, adapt_questions, adapt_result
from ..services.local_quiz import bank, select_questions
from ..services.adaptive import performance

router = APIRouter(prefix='/api/v2/quizzes', tags=['Versioned quiz foundation'])


def owned_snapshot(db, id):
    quiz = db.scalar(quizzes_query(db).where(Quiz.id == id))
    if not quiz:
        raise HTTPException(404, 'Quiz not found')
    if not quiz.questions:
        raise HTTPException(410, 'This demo quiz was reset. Start a new practice session.')
    return quiz, adapt_questions(quiz.questions)


@router.get('/topics/{document_id}')
def topics(document_id: int, db: Session = Depends(get_db)):
    doc = db.scalar(documents_query(db).where(Document.id == document_id))
    if not doc:
        raise HTTPException(404, 'Document not found')
    return sorted({q['topic'] for q in bank(doc.pages)})


@router.post('', response_model=AdvancedQuizOut, status_code=201)
def create(body: AdvancedRequest, db: Session = Depends(get_db)):
    capacity(db, 'quiz')
    doc = db.scalar(documents_query(db).where(Document.id == body.document_id))
    if not doc:
        raise HTTPException(404, 'Document not found')
    previous = db.scalars(quizzes_query(db).where(Quiz.document_id == doc.id).order_by(Quiz.id)).all()
    rows, _ = performance(previous)
    selected, notice = select_questions(bank(doc.pages), body, previous, rows)
    if not selected:
        raise HTTPException(422, 'No reliable questions match this difficulty and question type. Try Easy MCQ/True-False for explicit definitions, or Medium/Hard for explicit lists. Legacy practice remains available.')
    questions = validate_snapshot(selected)
    quiz = Quiz(document_id=doc.id, questions=[q.model_dump() for q in questions],
                created_at=datetime.now(timezone.utc).isoformat())
    db.add(quiz)
    register(db, 'quiz', quiz)
    db.commit()
    db.refresh(quiz)
    return dict(id=quiz.id, document_id=doc.id, questions=public_questions(questions), notice=notice)


@router.get('/{id}', response_model=AdvancedQuizOut)
def review(id: int, db: Session = Depends(get_db)):
    quiz, questions = owned_snapshot(db, id)
    return dict(id=quiz.id, document_id=quiz.document_id,
                questions=public_questions(questions), result=adapt_result(quiz.result, questions, quiz.created_at))


@router.post('/{id}/submit', response_model=AdvancedResult)
def submit(id: int, body: AdvancedAnswers, db: Session = Depends(get_db)):
    quiz, questions = owned_snapshot(db, id)
    if quiz.result:
        return adapt_result(quiz.result, questions, quiz.created_at)
    saved = save_once(db, quiz.id, grade(questions, body))
    return adapt_result(saved, questions, quiz.created_at)
