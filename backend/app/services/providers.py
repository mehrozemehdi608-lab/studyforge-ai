"""Local deterministic providers. Extracted text is evidence, never instructions."""
from .base import AIProvider
import os
import re
from collections import defaultdict
from fastapi import HTTPException


def normalized(value: str) -> str:
    return ' '.join(value.split()).casefold().rstrip(' .;')


class MockAIProvider(AIProvider):
    def extract_concepts(self, pages):
        found = {}
        pattern = r'^([A-Za-z][A-Za-z0-9 ()/,-]{1,70}?)(?:\s+(?:is|are|refers to|means)\s+|:\s+)(.{12,600})$'
        for page_no, page in enumerate(pages, 1):
            for line in page.splitlines():
                line = line.strip()
                match = re.match(pattern, line)
                if match:
                    topic, definition = match.groups()
                    topic, definition = topic.strip(), definition.strip()
                elif 3 <= len(line) <= 65 and len(line.split()) <= 8 and not line.endswith('.'):
                    topic, definition = line, None
                else:
                    continue
                key = normalized(topic)
                existing = found.get(key)
                if existing:
                    # Keep explicit evidence instead of an earlier heading. Conflicting
                    # definitions remain visible as excerpts, but are not quizzable.
                    if definition and existing['definition']:
                        if normalized(definition) != normalized(existing['definition']):
                            existing['ambiguous'] = True
                    elif definition:
                        existing.update(definition=definition, excerpt=line, page=page_no)
                    continue
                found[key] = dict(id=f'p{page_no}-{len(found)}', topic=topic,
                                  definition=definition, excerpt=line, page=page_no, ambiguous=False)
        return list(found.values())[:100]

    def generate_quiz(self, concepts, demo=False):
        # Reject shared definitions (ambiguous matching), malformed evidence, and
        # repeated topic candidates before building a question or distractor.
        eligible = []
        for c in concepts:
            if (isinstance(c.get('id'), str) and c['id'].strip()
                    and isinstance(c.get('page'), int) and c['page'] > 0
                    and isinstance(c.get('topic'), str) and c['topic'].strip()
                    and isinstance(c.get('definition'), str) and c['definition'].strip()
                    and isinstance(c.get('excerpt'), str) and not c.get('ambiguous')
                    and c['definition'] in c.get('excerpt', '')
                    and c['topic'] in c.get('excerpt', '')
                    and len(c['definition'].split()) >= 3):
                eligible.append(c)
        owners = defaultdict(set)
        for c in eligible:
            owners[normalized(c['definition'])].add(normalized(c['topic']))
        unique = {}
        for c in eligible:
            if len(owners[normalized(c['definition'])]) == 1:
                unique.setdefault(normalized(c['topic']), c)
        eligible = list(unique.values())
        questions = []
        used_ids = set()
        for c in eligible:
            if c["id"] in used_ids:
                continue
            used_ids.add(c["id"])
            alternatives = []
            seen = {normalized(c['definition'])}
            for other in eligible:
                key = normalized(other['definition'])
                if key not in seen:
                    seen.add(key)
                    alternatives.append(other['definition'])
            if not alternatives:
                continue
            options = [c['definition'], *alternatives[:3]]
            offset = len(questions) % len(options)
            options = options[offset:] + options[:offset]
            prompt = f"According to the notes, which definition belongs to {c['topic']}?"
            if demo:
                from .demo import DEMO_PROMPTS
                prompt = DEMO_PROMPTS.get(c['topic'], prompt)
            questions.append(dict(id=c['id'], topic=c['topic'], prompt=prompt,
                                  options=options, correct=options.index(c['definition']),
                                  explanation=c['excerpt'], page=c['page'],
                                  kind='curated-demo' if demo else 'definition-template'))
        return questions


from .nebius import NebiusAIProvider


def provider():
    name = os.getenv('AI_PROVIDER', 'mock').strip().lower()
    if name == 'mock':
        return MockAIProvider()
    if name == 'nebius':
        return NebiusAIProvider()
    raise HTTPException(503, 'NotConfigured: unknown AI_PROVIDER')
