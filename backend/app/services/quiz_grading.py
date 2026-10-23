"""Local grading only: no generation, model calls, or changes to legacy scores."""
from datetime import datetime, timezone

from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy import JSON, or_, update

from ..models import Quiz
from ..quiz_contracts import private_questions


def require_legacy(questions):
    # Reject unknown/new versions too; never accidentally use index-based grading.
    if any(not isinstance(q, dict) or 'schema_version' in q or 'question_type' in q for q in questions):
        raise HTTPException(409, 'This quiz requires the versioned quiz API.')


def validate_snapshot(questions):
    try:
        parsed = private_questions.validate_python(questions)
        if not 1 <= len(parsed) <= 20 or len({q.id for q in parsed}) != len(parsed):
            raise ValueError('Invalid question collection')
        return parsed
    except (ValidationError, ValueError, TypeError):
        # Validation errors can contain private keys/excerpts. Never return them.
        raise HTTPException(409, 'Quiz format is unsupported or invalid. No answers were processed.')


def adapt_questions(questions):
    """Read-time adapter only; never rewrite legacy snapshots or infer difficulty."""
    if any('schema_version' in q or 'question_type' in q for q in questions):
        return validate_snapshot(questions)
    try:
        adapted = []
        for q in questions:
            if type(q['correct']) is not int or not 0 <= q['correct'] < len(q['options']):
                raise ValueError('Invalid legacy key')
            adapted.append(dict(schema_version=2, engine_version='legacy', id=q['id'],
                kind=q.get('kind', 'definition-template'), topic=q['topic'], prompt=q['prompt'],
                page=q['page'], difficulty='unrated', question_type='single_select',
                options=[dict(id=str(i), text=text) for i, text in enumerate(q['options'])],
                correct_option_id=str(q['correct']), explanation=q['explanation'],
                fact_id=q['id'], rule_id='legacy-adapter'))
        return validate_snapshot(adapted)
    except (KeyError, TypeError, ValueError):
        raise HTTPException(409, 'Quiz format is unsupported or invalid. No answers were processed.')


def adapt_result(result, questions, created_at):
    if not result or result.get('schema_version') == 2:
        return result
    # Legacy details store display text rather than indices; options are unique.
    details = []
    for q, detail in zip(questions, result['details'], strict=True):
        selected = next(o.id for o in q.options if o.text == detail['selected'])
        details.append(dict(**detail, question_id=q.id, question_type='single_select',
            difficulty='unrated', answer=dict(question_type='single_select', option_id=selected),
            expected_answer=dict(question_type='single_select', option_id=q.correct_option_id)))
    return dict(schema_version=2, score=result['score'],
                completed_at=result.get('completed_at') or created_at, details=details)


def public_questions(questions):
    # Explicit allowlist rather than dumping private models and removing keys.
    fields = {'schema_version', 'engine_version', 'id', 'kind', 'topic', 'prompt', 'page', 'question_type', 'options', 'difficulty'}
    return [q.model_dump(include=fields) for q in questions]


def grade(questions, body):
    if set(body.answers) != {q.id for q in questions}:
        raise HTTPException(422, 'Answer every question; unknown question IDs are not allowed.')
    details = []
    for q in questions:
        answer = body.answers[q.id]
        if answer.question_type != q.question_type:
            raise HTTPException(422, 'Answer type does not match the saved question.')
        if q.question_type == 'true_false':
            expected = dict(question_type=q.question_type, value=q.correct_answer)
            correct = answer.value == q.correct_answer
            selected_text = 'True' if answer.value else 'False'
            expected_text = 'True' if q.correct_answer else 'False'
        else:
            selected = {answer.option_id} if q.question_type == 'single_select' else set(answer.option_ids)
            options = {o.id: o.text for o in q.options}
            if not selected <= options.keys():
                raise HTTPException(422, 'Unknown answer option.')
            keys = {q.correct_option_id} if q.question_type == 'single_select' else set(q.correct_option_ids)
            expected = dict(question_type=q.question_type, **(
                {'option_id': q.correct_option_id} if q.question_type == 'single_select'
                else {'option_ids': [o.id for o in q.options if o.id in keys]}))
            correct = selected == keys  # Exact-set, all-or-nothing; one analytics observation.
            selected_text = '; '.join(o.text for o in q.options if o.id in selected)
            expected_text = '; '.join(o.text for o in q.options if o.id in keys)
        details.append(dict(question_id=q.id, question_type=q.question_type, topic=q.topic,
                            correct=correct, selected=selected_text, expected=expected_text,
                            explanation=q.explanation, page=q.page, answer=answer.model_dump(),
                            expected_answer=expected, difficulty=q.difficulty))
    return dict(schema_version=2, score=round(100 * sum(d['correct'] for d in details) / len(details)),
                completed_at=datetime.now(timezone.utc).isoformat(), details=details)


def save_once(db, quiz_id, result):
    """Same first-submission-wins semantics as legacy, including reset races."""
    db.execute(update(Quiz).where(Quiz.id == quiz_id, Quiz.questions != [],
        or_(Quiz.result.is_(None), Quiz.result == JSON.NULL)).values(result=result))
    db.commit()
    db.expire_all()
    saved = db.get(Quiz, quiz_id)
    if not saved:
        raise HTTPException(404, 'Quiz not found')
    if not saved.questions:
        raise HTTPException(410, 'This demo quiz was reset. Start a new practice session.')
    return saved.result
