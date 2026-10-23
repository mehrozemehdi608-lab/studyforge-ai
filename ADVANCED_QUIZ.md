# Advanced local quiz engine

Classic practice and its provider interface remain operational. On Practice quizzes,
choose **Try advanced local practice**, select a document, difficulty, question types,
and 5/10/15/20 questions. Advanced generation is entirely local and deterministic;
it never invokes the optional Nebius provider or any external model.

## Supported evidence and complexity

- Explicit definitions: `Gravity is the attraction between bodies with mass.`
  Supported separators remain `is`, `are`, `means`, `refers to`, and `: `.
- Easy: term-to-definition matching and affirmation/negation of explicit definitions.
- Medium: definition-to-term matching, definition assertions, and membership of two-item lists.
- Hard: membership, complete-group matching, and conjunction/negation of lists with at least three items.
- Difficulty describes template complexity, not a calibrated assessment of ability.
  Not every type/difficulty combination is available for every document.

Explicit lists must have a named header and semicolons, or consecutive bullet items:

```text
Vector examples includes: velocity; acceleration; force.
Scalar examples includes: energy; mass; temperature.
Review pair contains:
- gravity
- velocity
```

Accepted list headers use `includes:`, `contains:`, or `consists of:`. Lists require
2–8 distinct items. Commas and conjunctions are not guessed as item boundaries.
Multiple-answer options need at least one distinct distractor from another explicit
list or source term. Questions ask which items are *explicitly listed*, not whether
unlisted items are scientifically false. Complete-group MCQs require another distinct list.
False assertions logically negate explicit source statements; missing information
is never treated as proof of falsity. Negation is visibly emphasized with NOT.

Conflicting definitions/lists, shared definitions, headings without evidence, and
unsupported prose are excluded. Original excerpts and page references accompany
results. Notes can still be incorrect; textual grounding does not verify scientific truth.
PDF line wrapping, tables, non-English definitions, and unstructured prose limit coverage.

The unchanged bundled sample supports Easy and Medium definition questions.
Use the synthetic lists above in a test PDF for Hard/multiple-answer practice.
Insufficient evidence returns fewer questions plus a notice, or HTTP 422 when none
match. Classic practice is an explicit fallback; settings are never silently relaxed.

## Selection and correctness

Canonical IDs bind each rule to document content and source evidence. Exact duplicate
facts are consolidated. Each session uses a fact once, preventing another template
from revealing its answer. Selection favors evidence not seen in the owner's last
five sessions, then topic coverage, weak-topic performance, and question-type diversity.
When the pool is exhausted, repeats are disclosed rather than creating new claims.
Distractors are source-derived; definition alternatives favor lexical/length similarity.
Question wording tests literal pairings to avoid claiming semantic exclusivity.

MCQ answers use option IDs; True/False answers use strict booleans; multiple-answer
answers use distinct option IDs and exact-set equality. There is no partial credit.
Each question produces one primary-topic correctness outcome. Quiz percentages,
recent-five-answer accuracy, the 70% weak-topic threshold, and historical scores retain
their existing meanings. First submission wins atomically, including concurrent requests.

## API and storage compatibility

- `POST /api/quizzes` and legacy submission/review continue unchanged for legacy quizzes.
- `GET /api/v2/quizzes/topics/{document_id}` returns locally quizzable topics.
- `POST /api/v2/quizzes` accepts `document_id`, `topics`, `count`, `difficulty`,
  and `question_types` (`single_select`, `true_false`, `multi_select`).
- `GET /api/v2/quizzes/{id}` exposes public questions and, after submission, results.
- `POST /api/v2/quizzes/{id}/submit` accepts `schema_version: 2` and a question-ID map:

```json
{
  "schema_version": 2,
  "answers": {
    "question-id": {"question_type": "single_select", "option_id": "option-id"},
    "boolean-id": {"question_type": "true_false", "value": false},
    "list-id": {"question_type": "multi_select", "option_ids": ["first-id", "second-id"]}
  }
}
```

`kind` remains generator provenance, separate from `question_type`. Version, engine,
rule, fact, and difficulty metadata live inside existing JSON snapshots. No schema
migration or historical rewrite is required. A read-time adapter exposes legacy
quizzes through v2 with `difficulty: unrated`, preserving original snapshots/results.
Legacy endpoints reject advanced snapshots with 409 instead of attempting index grading.
Analytics adds a history version marker so review links choose the proper interface.

Clients cannot import authored questions or answer keys. Public question schemas omit
correct answers, explanations, and private fact/rule fields. Only saved server-side
snapshots are graded. All endpoints reuse account/visitor scope, CSRF protections,
quotas, expiration, and reset behavior; PDF limits and authentication are unchanged.

## Verification

Tests use synthetic source PDFs and the existing isolated test database. Run the
backend suite from `backend` with `..\.venv\Scripts\python.exe -m pytest -q`;
run `npm test`, `npx tsc -b`, and `npm run build` from `frontend`.
No tests require external inference or production credentials.
