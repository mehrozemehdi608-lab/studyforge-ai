"""Bounded, deterministic extractive templates. No models or external requests.

Question wording tests explicit pairings/list membership, not unstated semantics.
False statements negate an explicit assertion, never an absent fact. List questions
use a closed, quoted list; an unlisted item is not claimed false in the real world.
"""
import hashlib
import json
import re
from collections import Counter

from .providers import MockAIProvider, normalized

ENGINE = 'local-rules-2.0'


def digest(*parts):
    return hashlib.sha256(json.dumps(parts, ensure_ascii=False, sort_keys=True).encode()).hexdigest()[:32]


def lists(pages):
    found = []
    header = re.compile(r'^([A-Za-z][A-Za-z0-9 ()/,-]{1,70}?)\s+(?:includes|contains|consists of):\s*(.*)$')
    bullet = re.compile(r'^\s*(?:[-*•]|\d+[.)])\s+(.{1,120})$')
    for page, text in enumerate(pages, 1):
        lines = text.splitlines()
        for i, line in enumerate(lines):
            match = header.fullmatch(line.strip())
            if not match:
                continue
            topic, inline = match.groups()
            excerpt = line.strip()
            if inline:
                # Only explicit semicolon-separated items; never guess comma/conjunction boundaries.
                items = [item.strip().rstrip('.') for item in inline.split(';')]
            else:
                items = []
                invalid = False
                for following in lines[i + 1:i + 11]:
                    item = bullet.fullmatch(following)
                    if not item:
                        invalid = bool(re.match(r'^\s*(?:[-*•]|\d+[.)])\s+', following))
                        break
                    items.append(item.group(1).strip().rstrip('.'))
                    excerpt += '\n' + following
                if invalid:
                    continue
            if (2 <= len(items) <= 8 and all(1 <= len(x) <= 120 for x in items)
                    and len({normalized(x) for x in items}) == len(items) and len(excerpt) <= 1800):
                found.append(dict(topic=topic, items=items, excerpt=excerpt, page=page))
            if len(found) >= 100:
                break
        if len(found) >= 100:
            break
    # Same topic with different lists is ambiguous; repeated identical lists are one fact.
    signatures = {}
    for fact in found:
        signatures.setdefault(normalized(fact['topic']), set()).add(tuple(sorted(normalized(x) for x in fact['items'])))
    unique = {}
    for fact in found:
        key = normalized(fact['topic'])
        if len(signatures[key]) == 1:
            unique.setdefault(key, fact)
    return list(unique.values())


def bank(pages):
    concepts = MockAIProvider().extract_concepts(pages)
    # Screen conflicts/shared definitions without requiring a second term for True/False.
    owners = {}
    for c in concepts:
        if c['definition']:
            owners.setdefault(normalized(c['definition']), set()).add(normalized(c['topic']))
    definitions = [c for c in concepts if c['definition'] and not c['ambiguous']
                   and len(c['definition'].split()) >= 3
                   and len(owners[normalized(c['definition'])]) == 1
                   and not re.search(r'\b(?:includes|contains|consists of)$', c['topic'])]
    list_facts = lists(pages)
    document_hash = digest(pages)
    questions = {}

    def add(fact, rule, level, kind, prompt, choices=None, correct=None):
        fact_id = digest(document_hash, fact['page'], normalized(fact['topic']), fact['excerpt'])
        qid = digest(ENGINE, fact_id, rule)
        q = dict(schema_version=2, engine_version=ENGINE, id=qid, fact_id=fact_id,
                 rule_id=rule, kind='local-rule', question_type=kind, topic=fact['topic'],
                 prompt=prompt, page=fact['page'], difficulty=level, explanation=fact['excerpt'])
        if choices:
            # Canonical option IDs survive rotation. Deterministic, not random or inferential.
            options = [dict(id=digest(normalized(value)), text=value) for value in choices]
            offset = int(qid[:4], 16) % len(options)
            q['options'] = options[offset:] + options[:offset]
            if kind == 'single_select':
                q['correct_option_id'] = digest(normalized(correct))
            else:
                q['correct_option_ids'] = [digest(normalized(x)) for x in correct]
        else:
            q['correct_answer'] = correct
        questions.setdefault(qid, q)

    for c in definitions:
        # Favor similar-length, lexically related alternatives, with stable tie breaks.
        words = set(normalized(c['definition']).split())
        others = sorted((o for o in definitions if normalized(o['topic']) != normalized(c['topic'])),
            key=lambda o: (-len(words & set(normalized(o['definition']).split())),
                           abs(len(o['definition']) - len(c['definition'])), normalized(o['topic'])))[:3]
        if others:
            add(c, 'definition-pair', 'easy', 'single_select',
                f'Which definition is explicitly paired with “{c["topic"]}” in the notes?',
                [c['definition'], *[o['definition'] for o in others]], c['definition'])
            add(c, 'term-pair', 'medium', 'single_select',
                f'Which term is explicitly paired with this definition in the notes: “{c["definition"]}”?',
                [c['topic'], *[o['topic'] for o in others]], c['topic'])
        add(c, 'affirm-definition', 'easy', 'true_false',
            f'According to the notes, is this statement true? “{c["excerpt"]}”', correct=True)
        add(c, 'deny-definition', 'easy', 'true_false',
            f'According to the notes, is this statement true? It is NOT true that: “{c["excerpt"]}”', correct=False)
        # Logical negation of the exact assertion, rather than a made-up alternative fact.
        add(c, 'negate-definition', 'medium', 'true_false',
            f'According to the notes, is this statement true? It is NOT true that: “{c["excerpt"]}”', correct=False)
        add(c, 'affirm-pairing', 'medium', 'true_false',
            f'True or false: the notes explicitly pair “{c["definition"]}” with the term “{c["topic"]}”.', correct=True)

    for fact in list_facts:
        level = 'medium' if len(fact['items']) == 2 else 'hard'
        negatives = sorted({c['topic'] for c in definitions} | {x for f in list_facts for x in f['items']})
        negatives = [x for x in negatives if normalized(x) not in {normalized(v) for v in fact['items']}]
        # Avoid synonymous/case-equivalent strings in options; this asks literal list membership.
        negatives = list({normalized(x): x for x in negatives}.values())[:2]
        if negatives:
            add(fact, 'explicit-list-members', level, 'multi_select',
                f'Which items are explicitly listed under “{fact["topic"]}” on page {fact["page"]}? Select all that apply.',
                [*fact['items'], *negatives], fact['items'])
        if len(fact['items']) >= 3:
            other_groups = ['; '.join(f['items']) for f in list_facts
                            if {normalized(x) for x in f['items']} != {normalized(x) for x in fact['items']}]
            group = '; '.join(fact['items'])
            if other_groups:
                add(fact, 'complete-list', 'hard', 'single_select',
                    f'Which complete group is explicitly listed under “{fact["topic"]}” on page {fact["page"]}?',
                    [group, *list(dict.fromkeys(other_groups))[:3]], group)
            add(fact, 'list-conjunction', 'hard', 'true_false',
                f'According to the list under “{fact["topic"]}” on page {fact["page"]}, are ALL these items explicitly listed? “{group}”', correct=True)
            add(fact, 'deny-list-conjunction', 'hard', 'true_false',
                f'True or false: it is NOT true that all of “{group}” are explicitly listed under “{fact["topic"]}” on page {fact["page"]}.', correct=False)
    return list(questions.values())


def select_questions(candidates, request, previous, topic_rows):
    candidates = [q for q in candidates if q['difficulty'] == request.difficulty
                  and q['question_type'] in request.question_types
                  and (not request.topics or q['topic'] in request.topics)]
    accuracy = {normalized(t['topic']): t['recent_accuracy'] for t in topic_rows}
    # Bound avoidance to the last five sessions; never read another owner's history.
    recent = {q.get('fact_id', q.get('id')) for quiz in previous[-5:] for q in quiz.questions}
    legacy_evidence = {(q.get('page'), normalized(q.get('topic', '')), q.get('explanation'))
                       for quiz in previous[-5:] for q in quiz.questions if 'schema_version' not in q}
    recent.update(q['fact_id'] for q in candidates
                  if (q['page'], normalized(q['topic']), q['explanation']) in legacy_evidence)
    chosen, facts, topics, types, truth_values = [], set(), Counter(), Counter(), Counter()
    while candidates and len(chosen) < request.count:
        candidates.sort(key=lambda q: (q['fact_id'] in recent, topics[normalized(q['topic'])],
            accuracy.get(normalized(q['topic']), 50), types[q['question_type']],
            truth_values[q['correct_answer']] if q['question_type'] == 'true_false' else 0, q['id']))
        q = candidates.pop(0)
        if q['fact_id'] in facts:
            continue  # Never ask the same evidence twice with a changed template/polarity.
        chosen.append(q)
        facts.add(q['fact_id'])
        topics[normalized(q['topic'])] += 1
        types[q['question_type']] += 1
        if q['question_type'] == 'true_false':
            truth_values[q['correct_answer']] += 1
    notice = ''
    if len(chosen) < request.count:
        notice = f'Only {len(chosen)} distinct, source-grounded questions are available for these settings; no extra questions were invented.'
    if any(q['fact_id'] in recent for q in chosen):
        notice += ' Some evidence is repeated because fresh questions are limited.'
    missing = set(request.question_types) - {q['question_type'] for q in chosen}
    if missing:
        labels = {'single_select': 'MCQ', 'true_false': 'True/False', 'multi_select': 'Multiple-answer'}
        notice += ' Not included in this session: ' + ', '.join(labels[x] for x in sorted(missing)) + '.'
    return chosen, notice.strip()
