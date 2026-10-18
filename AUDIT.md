# StudyForge AI functional audit

The existing application was improved in place. A consistent SQLite backup was taken before changes. Original document and quiz records were compared against that backup and preserved exactly; browser mutation tests ran on a separate disposable database. No schema migration or cloud service was introduced.

## Fixed

- A heading could suppress a later explicit definition of the same term. Explicit evidence now takes precedence without inventing text.
- Quiz candidates could be ambiguous when one term had conflicting definitions or multiple terms shared a definition. These candidates are excluded; normalized duplicates and malformed evidence are rejected.
- Quiz setup could start with insufficient source structure. It now displays actual available question counts, disables unavailable sessions, explains the limitation, and offers the demo.
- Topic scores previously merged identical labels across different documents. They now remain document-specific.
- Lifetime averages alone did not reflect recent recovery. Recommendations now use up to five recent answers while displaying exact lifetime counts and percentages.
- Recent attempts could be ordered by quiz creation instead of submission. New results record completion time; legacy timestamps remain unchanged.
- Roadmap links and same-page query changes could lose document/topic context. Links now open the correct notes and selected topic; suggested concepts appear first.
- Completed quizzes could not be reopened from history. Saved review now shows the original result, selected answers, expected answers, document, page, and exact source excerpt.
- Answer indices accepted coercible values such as booleans/strings. Strict integer validation now rejects them. Atomic scoring and idempotent responses prevent duplicate result counting.
- Demo reset was absent. Settings now has confirmation, cancellation, progress, error/success feedback, and a demo-only reset endpoint. Uploaded notes and results are preserved. Retired quiz IDs prevent stale links referring to new sessions.
- Upload validation failures offered a misleading connection-retry button. Connection retry now appears only for workspace connection failures.
- Mobile off-canvas links remained keyboard-accessible while hidden. Closed navigation is now hidden from interaction, with expanded/control attributes and scrollable navigation.
- A CSS rule added during polish collapsed chart widths against Recharts' internal zero-width wrapper. Browser visual QA caught it, and the rule was removed. Charts were then verified at desktop and mobile sizes.

## Polish and maintenance

The existing navy/purple design is retained. Improved upload keyboard focus, status/loading messages, source and provider labels, document action links, visible topic counts, readable lifetime/recent topic results, responsive spacing, chart sizing, and reset feedback. The empty progress chart uses an icon rather than illustrative score bars. Source is formatted; the React bootstrap is separate from testable application components. Chart dependencies are split into a production chunk, removing the previous large-bundle advisory.

## Verification

- pytest: 26 passing cases.
- Vitest: 18 passing tests across four files, including React UI interactions.
- TypeScript and Vite production build: passing.
- npm install audit: zero known vulnerabilities.
- Browser: all seven pages and navigation; upload and scan rejection; extracted text; concept/document switching; quiz controls, submission, scoring and explanations; topic-specific roadmap links; analytics; saved review; demo reset/cancel; uploaded-data preservation; desktop and mobile layouts.
- Original SQLite data: one document and two quiz records preserved exactly, including stored questions/results. No audit records added to the real workspace.

## Remaining limits

MOCK is deterministic, not real AI. English definition patterns can miss wrapped or unstructured text; source truth is not independently fact-checked. At least two distinct unambiguous definitions are required. Scans need external OCR. Data is local and single-user; no authentication or production upload-process isolation. Recent recommendations are transparent heuristics, not a validated educational model. Legacy quizzes have only creation timestamps, used as a history fallback. A dependency-level TestClient deprecation warning remains; tests pass. Nebius stays NotConfigured with no credentials or network inference.

View the updated app at http://127.0.0.1:5173; API docs at http://127.0.0.1:8000/docs. Windows setup and restart instructions are in README.md.


## StudyForge Discover implementation

Added Discover to the existing application without changing quiz scoring or deleting study records. Topic links and weak-topic reasons connect concepts, roadmap recommendations, and the new resource page. Optional YouTube Data API v3 and public Crossref clients validate metadata, cap results at three per section, cache successful/empty lookups for 24 hours, and show independent setup/error/fallback states. Explicit search sends only a selected topic; no AI inference is used. Research types, absent abstracts/statistics, attribution, live/cached provenance, and retrieval times remain explicit.

Changed files for this feature:

- `backend/app/models.py`: separate ResourceCache table.
- `backend/app/main.py`: Discover router and expiring-cache cleanup lifecycle.
- `backend/app/discover_schemas.py`: typed request, topic, resource, and provenance schemas.
- `backend/app/routers/discover.py`: source-topic validation, document-specific performance reasons, and search endpoints.
- `backend/app/services/discover.py`: optional YouTube/Crossref transports, metadata validation, ranking, rate handling, and caching.
- `backend/tests/test_discover.py`: mocked HTTP, upload-to-Discover, error, configuration, cache, source, and personalization tests.
- `backend/.env.example`: optional YouTube settings, research switch, and Crossref contact setting.
- `frontend/src/Discover.tsx`: topic selection, resource cards, provenance, external links, empty/error/loading states.
- `frontend/src/App.tsx`: Discover navigation/route and concept/roadmap links.
- `frontend/src/style.css`: responsive navy/purple Discover styling.
- `frontend/src/discover.test.tsx`: explicit search, no-key states, returned metadata, retries, topic switching, empty states, and concept links.
- `frontend/src/navigation.test.tsx`: all eight routes, including Discover.
- `scripts/backup.py`: excludes disposable external metadata cache from new study-data backups.
- `README.md`: setup, service behavior, documented API references, limitations, privacy, cache, and verification.
- `AUDIT.md`: this implementation/file report.

Verification: 104 backend tests, 28 frontend tests, TypeScript check, and production build pass. Automated external HTTP is mocked and guarded against real transport. Browser QA retrieved real public Crossref metadata for Overfitting, verified cache reuse, verified the no-key YouTube fallback, and checked 1280px/390px layouts without horizontal overflow. No real YouTube API or inference requests were made. Original documents and quizzes were compared byte-for-byte at the SQLite row level against the pre-change snapshot; only the new resource-cache table gained retrieved metadata.

Configuration still needed only for optional actual YouTube recommendations: an approved free YouTube Data API v3 key in the backend environment. Crossref public access and MOCK AI require no key. Both resource services can be disabled; external topic-search links remain useful. Crossref coverage, literal relevance matching, metadata completeness, source quality, paywalled full text, external availability, and service quotas remain practical limitations. Research metadata retrieval does not verify findings or peer review. One existing non-blocking Starlette TestClient deprecation warning remains.


## Hackathon presentation preparation

Added an optional seven-step walkthrough, a credential-free demo session with backend-enforced no-resource-API behavior, and an extracted source-page reader. Concepts now include source/practice/resource links and real weak-topic evidence; saved quiz reviews and Discover preserve topic context. Added skip-to-main, named navigation, route focus/scroll management, menu backdrop/close/Escape behavior, mobile keyboard containment, preference-storage resilience, improved sidebar contrast, loading-state gating, and responsive tour/source styling. The existing identity, provider selection, scoring, and study records remain intact.

New files: `frontend/src/Tour.tsx`, `frontend/src/Source.tsx`, `frontend/src/demo.ts`, `frontend/src/tour.test.tsx`, `DEMO_GUIDE.md`, and `HACKATHON_CHECKLIST.md`.
Updated: `frontend/src/App.tsx`, `frontend/src/Discover.tsx`, `frontend/src/quiz.ts`, `frontend/src/style.css`, `frontend/src/navigation.test.tsx`, `backend/app/discover_schemas.py`, `backend/app/routers/discover.py`, `backend/tests/test_discover.py`, `README.md`, and this report.

Verification: 105 backend and 37 frontend tests, TypeScript, and production build pass. Browser QA used `.audit/presentation-qa.db` rather than the user's main database, covering text upload, scanned rejection, source pages, a 67% sample quiz, a 100% focused uploaded-topic quiz, history/analytics/roadmap, offline Discover, tour replay/completion, mobile menu keyboard containment and focus restoration, and responsive widths. Original document, quiz, and AI-material rows were compared with `backups/studyforge-20261017-201826.db` and remain unchanged. No real inference or external resource API calls were needed for these demo checks. No dependency was added.

Source review confirmed file extension/signature, parser, encryption, size/page/text limits, and useful PDF errors; untrusted text remains escaped. External resource URLs remain constructed from validated IDs/DOIs or encoded topic searches, with safe new-tab links and independent sanitized failure notices. Frontend source contains no API key values, `.env` remains ignored, and the normal server runs MOCK with inference explicitly disabled. No Git repository or public submission exists yet. Actual NVIDIA/Nebius inference remains PENDING credits, approval, exact account model configuration, and successful live verification.

## GitHub and submission preparation — 17 October 2026

Added opt-in production bundle serving with SPA deep links, API/missing-asset 404 boundaries, and response headers. A separate public sample-preview mode refuses the primary/private database and disables uploads, reset, inference preparation, and resource API calls. Shared temporary progress is explicitly labeled; local features and scoring are unchanged. Basic per-process write throttling and a quiz-session cap bound casual preview writes, not production multi-user security. Browser review caught and corrected local/private wording in the shared preview.

Expanded .gitignore, added a redacted heuristic source/history audit and source manifest, prepared Windows GitHub CI, and added an explicit free Render template with automatic redeploy off. No Git repository, tracked files, commits/history, or remote currently exists; none was created or published. A clean heuristic source scan is not proof that all private content is absent, and actual publication still needs owner review and approval. No license has been selected on the owner's behalf.

README, deployment guide, submission guide, demo script, environment template, and checklist now explain credential-free functionality, cloud persistence limits, review steps, and pending organizer/model verification. No account, paid resource, external deployment, or real inference was initiated.

Verification: 114 backend tests, 38 frontend tests, TypeScript checks, and production build pass. Separate local production databases exercised actual HTTP PDF upload/extraction, focused concepts and quizzes, incorrect-answer recommendations, saved results, analytics, offline Discover, confirmation and demo reset preserving uploaded data, scanned/invalid PDFs, deep links, and public restrictions. The original document, quiz, and study-material rows match the pre-change SQLite backup exactly. Public cloud execution and GitHub CI remain unverified until approved publication/deployment.

## Vercel audit and implementation — 18 October 2026

The owner replaced Render with Vercel. Resumed the saved visitor-demo work, fixed the startup cleanup name collision and missing retry header, and completed server-side ownership and temporary-session behavior. Public PDFs run in a bounded disposable parser. A hashed opaque cookie isolates all source/concept/document, quiz/review/submission, history/analytics/adaptive, Discover, and reset routes. Expiration removes only owned temporary rows; existing local study rows and scoring formulas are preserved.

Prepared native Python 3.13/FastAPI configuration, app.frontend same-origin React serving, private bundle/upload exclusions, an explicit missing-asset/private-path boundary, runtime dependencies, and PostgreSQL JSONB/driver support. Vercel refuses local SQLite, insecure hosted cookies, unapproved inference, and non-public mode. A dedicated shared PostgreSQL database is required for the full workflow; Neon Free is proposed, not created. Database-backed leases/rate limits and transaction advisory locks replace process-memory assumptions for public writes/session creation/cold-start setup. Local SQLite remains supported. No long-running cleanup task is assumed on Vercel; authorization expiry is checked on requests and physical cleanup is opportunistic.

Current automated evidence: **134 backend tests passed, 0 failed; 40 frontend tests passed, 0 failed; TypeScript and production build passed.** One existing non-blocking Starlette TestClient/httpx deprecation warning remains. New tests cover two-visitor API isolation (including shared-sample attempts), expiry and cookie forgery, reset isolation preserving uploaded attempts, invalid/large/scanned/malformed PDFs, page/character limits, real child-process parsing/timeout, parser contention, request size and cross-site mutations, memory/storage failures, persistent database lease recovery, concurrent clients, optional Crossref/public YouTube fallback, PostgreSQL SQL/JSONB compilation, explicit Vercel SQLite rejection, and native frontend/API/deep-link/security boundaries. Existing repeated-attempt, adaptive, cache/error, provider, source, and navigation tests remain passing.

Browser evidence against a separate SQLite database through the native Vercel entrypoint on localhost: real synthetic PDF file-picker upload and extraction; concept/source-page/focused-practice links; deliberately incorrect answer, expected answer and source explanation; genuine saved review after refresh; actual chart/history/weak-topic evidence; Discover no-key/disabled-service fallbacks; seven-step tour on mobile; reset confirmation and uploaded-result preservation; malformed-file error preserving existing notes; keyboard skip-to-main focus. Desktop, 768px tablet and 390px mobile layouts were checked; mobile/tablet document widths stayed within the viewport. An independent HTTP client could not list/retrieve the browser visitor's document or quiz and had empty analytics. Browser evidence screenshots remain ignored/private in .audit; they are not submission assets.

The pinned PyMuPDF Linux ABI-compatible wheel downloaded successfully: about 24.6 MiB compressed / 58.8 MiB extracted. This confirms wheel availability and a modest parser dependency footprint, not a completed Vercel function build. TOML/JSON configuration and the PowerShell rehearsal helper parsed successfully. The owner database's documents, quizzes, and study_material rows were compared with the pre-change backup and preserved exactly.

**Not verified:** actual Neon/PostgreSQL execution, multi-instance cloud concurrency, Linux parser restrictions on Vercel, Vercel packaging/CDN/proxy cookies/cold starts/quotas, GitHub Actions execution, video recording/upload, official hackathon eligibility, or real NVIDIA/Nebius inference. No external accounts, database, paid resources, deployment, repository visibility changes, or GitHub push were performed during this phase. GitHub was read-only verified Private and personally owned. The next step is owner approval of reviewed source changes, then eligible free accounts/shared database and a preview deployment, followed by the documented live checks. No cloud or model requirement is marked fulfilled.

## PDF upload investigation (2026-10-18)

The exact reported upload-busy message was traced to the module-global parser semaphore. Replaced that guard and multiprocessing web-main bootstrap with a standalone bounded interpreter; retained the database-backed cross-instance write lease (extended to 75 seconds), upload/storage/session protections, and source persistence. Added real-worker and API workflow regressions. Windows verification: 160 backend tests passed; dedicated PostgreSQL test skipped without a test connection; 44 frontend tests passed; TypeScript/build passed. Browser upload/source/concept/quiz/refresh/analytics/roadmap verified on a separate temporary database. Direct live requests returned 403; production 503 was not reproduced and private logs, native Linux execution, and live Neon round-trips remain unverified. See PDF_UPLOAD_FIX.md. No push, deployment, production configuration, or billing changes.
