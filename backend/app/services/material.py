"""Read-only page loads; inference requires explicit preparation."""
import hashlib
import json
from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from ..models import StudyMaterial
from .providers import provider, MockAIProvider


def material(doc, db, prepare=False):
    ai = provider()
    if isinstance(ai, MockAIProvider):
        concepts = ai.extract_concepts(doc.pages)
        return concepts, ai.generate_quiz(concepts, doc.demo)
    ai.check_configuration()
    key = hashlib.sha256(json.dumps([doc.id, doc.pages, ai.fingerprint]).encode()).hexdigest()
    cached = db.get(StudyMaterial, key)
    if cached:
        return cached.concepts, cached.questions
    if not prepare:
        raise HTTPException(409, 'PreparationRequired: Prepare AI study material to send this document text to the configured NEBIUS model. Page loads never run inference.')
    concepts = ai.extract_concepts(doc.pages)
    questions = ai.generate_quiz(concepts, doc.demo)
    if not concepts:
        raise HTTPException(422, 'No reliably grounded explicit definitions returned. Review the extracted text or use more structured notes.')
    if len(concepts) >= 4 and not questions:
        raise HTTPException(422, 'No reliable four-option questions survived validation. No new material was saved; try more structured notes.')
    db.add(StudyMaterial(key=key, document_id=doc.id, concepts=concepts, questions=questions))
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        cached = db.get(StudyMaterial, key)
        if not cached:
            raise
        return cached.concepts, cached.questions
    return concepts, questions
