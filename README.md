# StudyForge AI

A source-grounded adaptive study workspace for text-based lecture PDFs. Built locally for the Nebius × NVIDIA Global AI Hackathon 2026 project brief using React, TypeScript, FastAPI, and SQLite.

**Runs without credentials in MOCK mode. MOCK is deterministic, not real AI.** The optional NVIDIA Nemotron / Nebius Token Factory provider is implemented and tested with mocked HTTP, but **real inference is pending credits, approval, exact model configuration, and successful live verification**. No claim is made that the hackathon's model-use or eligibility requirements have been fulfilled. There is no chatbot.

## Features

- Validated PDF uploads, page text extraction, document library, and an extracted source-page reader.
- Concepts with explicit definitions and exact source excerpts; unsupported facts are not invented.
- Curated demo prompts and reliable definition-based quizzes with answers, source explanations, and saved history.
- Advanced local practice alongside classic quizzes: versioned single-choice, True/False, and exact-set multiple-answer grading; Easy/Medium/Hard template settings, source explanations, recent-evidence avoidance, and topic diversity. No language models or credentials required. [Engine details and supported note formats](ADVANCED_QUIZ.md).
- Document-specific weak-topic tracking, progress charts, and study recommendations explaining recent/lifetime evidence.
- StudyForge Discover: optional YouTube and Crossref metadata, local caching, source labels, and honest search fallbacks.
- Seven-step optional tour, contextual concept/source/practice/resource links, keyboard navigation, and responsive navy/purple design.
- Credential-free demo session that blocks external resource lookups without deleting study records.
- Optional same-origin production serving and restricted, visitor-isolated temporary public demo.
- Opt-in Google OIDC login and persistent account-owned study records; secure server-managed sessions, profile sidebar, and sign-out. Disabled by default; live Google verification is pending. See [Google setup and rollout](GOOGLE_AUTH_SETUP.md).

## Quick start on Windows PowerShell

Google authentication is an optional, locally implemented feature awaiting credentials and approved preview testing. Leave `AUTH_MODE=disabled` for the existing credential-free app. It adds account tables without claiming/deleting anonymous study records. Login expiry does not delete account documents or quiz history; bounded hosted storage/upload quotas still apply. [Exact callback URIs, Vercel variables, Google Cloud steps, migration and rollback](GOOGLE_AUTH_SETUP.md).

Use free Node.js 24 and standard CPython 3.13 (the tested runtime family), plus Git if you want repository checks. This workspace has a local runtime, but `.python/` and `.venv/` are not distributed. On a fresh machine, install Python/Node from their official sources first; use `py -3.13` or the actual interpreter path if Windows resolves `python` to a Store alias.

From the project root:

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.lock.txt
if (!(Test-Path backend/.env)) { Copy-Item backend/.env.example backend/.env }
npm ci --prefix frontend
```

The environment-copy command preserves existing configuration. Never copy a sample database over your working database. Default settings are MOCK with real inference disabled; no account, API key, credit card, paid service, or Docker is required for local development.

Backend terminal:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Frontend terminal (project root):

```powershell
npm run dev --prefix frontend -- --port 5173
```

Open [StudyForge](http://127.0.0.1:5173/) and [API documentation](http://127.0.0.1:8000/docs). Launch the backend from `backend/` so `.env` and the relative SQLite path resolve consistently. `scripts/start.ps1` is an optional helper; avoid duplicate servers on occupied ports.

## A working demo in three minutes

1. Choose **Start demo** or **Guided tour**. The optional welcome can be skipped and the tour replayed.
2. Select **Foundations of machine learning**: two original curated pages, eight explicit definitions, and two heading candidates.
3. Inspect a concept, its exact source page, and the focused study links. Uploaded PDFs remain distinct from bundled notes.
4. Take a three-question quiz, intentionally miss one answer, submit, and inspect the source explanation.
5. Review actual analytics and the roadmap. Earlier attempts remain intact; recommendations explain their evidence.
6. Open Discover. In demo mode it shows labeled search links, never fabricated/cached live recommendations or resource API calls.
7. Show Settings and disclose that real NVIDIA/Nebius inference remains pending.

New attempts are real records. Entering/exiting demo or skipping/finishing the tour never resets progress. **Settings → Reset demo progress** requires confirmation and clears only demo attempts; do not use it on history you want to retain. Local uploaded-document progress remains intact. Public demo permits bounded temporary uploads and resets only the current visitor’s sample progress.

[Timed demo script](DEMO_GUIDE.md) · [Hackathon checklist](HACKATHON_CHECKLIST.md) · [Submission guide](SUBMISSION_GUIDE.md) · [Deployment guide](DEPLOYMENT_GUIDE.md)

## Architecture

```mermaid
flowchart LR
    UI[React / Vite / TypeScript] --> API[FastAPI typed REST API]
    API --> PDF[PyMuPDF text extraction]
    API --> Providers[AIProvider interface]
    Providers --> Mock[MOCK deterministic rules]
    Providers -. optional approved configuration .-> Nebius[Nebius / NVIDIA Nemotron]
    API --> SQLite[(Local SQLite)]
    API --> Adaptive[Deterministic scoring and recommendations]
    API -. explicit optional search .-> Resources[YouTube / Crossref metadata]
```

`frontend/src/` contains routed screens, the tour, source reader, typed API client, and interaction tests. `backend/app/routers/` contains study and Discover endpoints; `services/` contains providers, evidence validation, adaptive logic, cache, and external metadata clients. SQLAlchemy models/schemas separate stored state and typed contracts. `hosting.py` adds opt-in production serving/public safeguards. `scripts/` contains local launch, backup, isolated fixtures, preview, and release-audit helpers. No service account or paid SDK is needed.

Vite proxies relative `/api` calls locally. Local SQLite development remains unchanged. The selected hosted target is **Vercel Hobby**, using the native Python/FastAPI entrypoint and the same React/Vite frontend. The full hosted upload/history workflow additionally needs a dedicated shared PostgreSQL database (proposed Neon Free); Vercel scratch SQLite is explicitly rejected. No Vercel/Neon account, preview deployment, or live database has been created. Real packaging, Linux runtime, CDN behavior, and PostgreSQL execution remain unverified until an approved preview. See [Vercel settings and limitations](VERCEL_DEPLOYMENT.md) and [deployment guide](DEPLOYMENT_GUIDE.md).

Public mode provides server-managed one-hour anonymous sessions, server-side document/quiz ownership, visitor-specific analytics/adaptive history, and visitor-only sample reset. Public text-PDF limits are 4 MiB, 20 pages, 100,000 extracted characters, three uploads and 50 quiz records per visitor. Body/parser timeouts, a database-backed write lease/rate budget, global record/storage caps, and opportunistic expiry cleanup bound the temporary demo. Only nonsensitive demonstration PDFs should be used. HTTP-only cookies identify anonymous visitors; they are not permanent accounts or recovery credentials. Crossref retrieval is optional; public YouTube remains an honest search-link fallback. No real NVIDIA/Nebius inference is enabled.

## Configuration and provider status

Keep real credentials only in backend environment variables or an ignored `.env`. Never use Vite variables for secrets. `.env.example` has blank credential placeholders.

| Setting | Default / purpose |
| --- | --- |
| `AI_PROVIDER` | `mock`; `nebius` requires explicit configuration and does not silently fall back. |
| `DATABASE_URL` | `sqlite:///./studyforge.db`; existing local study data persists until the file is deliberately changed/deleted. |
| `NEBIUS_INFERENCE_ENABLED` | `false`; keep disabled during the pending-credit phase. |
| `NEBIUS_BASE_URL` | Documented default `https://api.tokenfactory.nebius.com/v1/`; configurable HTTPS API base URL. |
| `NEBIUS_MODEL`, `NEBIUS_API_KEY` | Blank. Require an approved exact account model ID with JSON Schema support and approved credentials before real use. No model availability is assumed. |
| `NEBIUS_TIMEOUT_SECONDS`, `NEBIUS_MAX_OUTPUT_TOKENS` | 60 seconds / 8192 tokens, bounded configuration. Confirm model limits before enabling. |
| `DISCOVER_YOUTUBE_ENABLED`, `YOUTUBE_API_KEY` | Enabled only with an optional key; blank key yields setup notice and a YouTube topic search link. |
| `DISCOVER_RESEARCH_ENABLED`, `CROSSREF_MAILTO` | Public Crossref search enabled on explicit action; no key/account required, optional real contact email for the polite pool. |
| `FRONTEND_DIST` | Blank for Vite development; e.g. `../frontend/dist` from backend for production serving. |
| `PUBLIC_DEMO` | `false`; visitor-isolated one-hour public demo; shared PostgreSQL required on Vercel. |

### Optional Nemotron integration

The provider follows the [official Token Factory chat-completions format](https://docs.tokenfactory.nebius.com/quickstart) and [JSON Schema output format](https://docs.tokenfactory.nebius.com/ai-models-inference/json). After future approval/configuration, **Prepare AI study material** explicitly sends document text; page loads, uploads, scoring, and recommendations never infer automatically. Up to two requests prepare concepts/questions; validated material is cached by document content, endpoint/model, and validation version. No automatic retries, secret storage in cache, or silent truncation occurs. Limits are 60,000 extracted input characters and 1 MB response size. Timeouts, auth/quota/model errors, refusal, malformed JSON, and unsupported evidence have sanitized failure paths.

Accepted AI concepts must quote explicit source definitions with valid pages/excerpts. AI questions are conservatively limited to exact definition matching: four distinct source definitions, one locally validated correct index, a canonical prompt, and an exact source explanation/reference. Arbitrary semantic questions/paraphrases are rejected; at least four validated concepts are required. Source truth and all possible semantic ambiguity are not independently verified. **Actual model behavior, latency, costs, and account compatibility remain untested.**

### Optional Discover integrations

Discover sends only the selected topic on **Find resources**, never the PDF text or quiz history. YouTube uses official `search.list` (relevance, video-only, strict safe search, educational query terms) and `videos.list` (snippet/statistics). StudyForge favors full title topic matches, then actual views within match groups, with API order as a tie-breaker. This is product sorting, not a YouTube quality score. Titles/channels/thumbnails/views are returned metadata; absent values stay absent. No real-key YouTube test has been performed. To enable later, follow the [official free-quota/API-key setup](https://developers.google.com/youtube/v3/getting-started), restrict the key, configure it server-side, and stay within the current console quota. No account or key creation is needed now.

Crossref uses its [public metadata API](https://www.crossref.org/documentation/retrieve-metadata/rest-api/access-and-authentication/), named User-Agent, optional real `mailto`, serialized conservative requests, response rate headers, and Retry-After cooldown. [Current query-limit announcement](https://community.crossref.org/t/refining-rest-api-limits-for-improved-stability-and-reliability/16137). Relevant records need a title, DOI, named authors/group, publication year, and matching topic terms. Journal articles, conference papers, preprints/posted content, and chapters are labeled separately; general web pages are not presented as papers. Abstract excerpts appear only if supplied by the API, stripped to plain text. Coverage, source rights, peer review, accuracy, retractions, and full-text access vary; a DOI/indexed record is not a guarantee of findings or free full text.

Both services cap displayed results at three. Successful and empty responses cache for 24 hours; errors/credentials do not. Startup/search purge expired entries; local servers also clean periodically. Source sections show retrieval time and live/cached/setup/disabled/unavailable status. Stopped apps purge expired cache at next startup; the backup helper omits external cache rows. One failed service does not suppress the other, and external search links remain useful. Local offline demo mode blocks API lookups. Public visitor mode permits optional Crossref retrieval and always uses YouTube search links without a key.

## Data and algorithm limits

- Local PDF limits: 10 MiB, 200 pages, 2 million extracted characters. Public demo: 4 MiB, 20 pages, 100,000 characters. Extension/signature/parser/password/text are checked. Scans need OCR; original binaries/layout are not retained. PDF text is untrusted, rendered safely, and never treated as executable instructions.
- MOCK extracts short headings and explicit `Term is/are/means/refers to definition` / `Term: definition` lines. It can miss split lines or misclassify prose. Conflicting/shared definitions and duplicate questions/options are excluded. Uploaded-note templates need at least two distinct definitions and may have two to four options. The requested count is capped by reliable availability, not filled with invented questions.
- Demo prompts are curated and definitions are original summaries checked against [scikit-learn](https://scikit-learn.org/stable/supervised_learning.html). Page references identify bundled/uploaded source text, not invented external citations.
- Lifetime accuracy is correct/total; recent accuracy uses the last five topic answers per document. Weak means recent accuracy below 70%. Scores round to whole percentages. First-submission scoring is idempotent; completed attempts drive history. Older records retain creation timestamps where no completion time exists.
- Local mode is one trusted user on localhost, with no authentication or user isolation. Do not expose that personal workspace. Public visitor mode uses server-side ownership, one-hour anonymous sessions, bounded temporary uploads, and visitor-only sample reset. It requires shared PostgreSQL on Vercel. It is a limited demonstration, not a permanent private student service.

## Tests, release checks, and screenshots

```powershell
Push-Location backend
..\.venv\Scripts\python.exe -m pytest -q
Pop-Location
npm test --prefix frontend
npm run build --prefix frontend
.\.venv\Scripts\python.exe scripts/release_check.py --history
```

The build runs TypeScript before Vite. External HTTP is mocked in automated tests; no paid service is needed. Latest results and historical audit details are in [AUDIT.md](AUDIT.md). The Windows CI workflow is committed in the private repository; current local checks do not establish a successful GitHub Actions run. One existing non-blocking Starlette TestClient deprecation warning is known.

The release checker creates an ignored local source manifest with hashes and redacted finding locations; it validates `.gitignore` using an isolated temporary Git repository. It does not initialize this workspace or publish anything. Pattern scans cannot prove absence of all sensitive content. A private GitHub repository is connected. Run tracked/history checks again before any approved push; no push is authorized by preparation alone.

For screenshots, use only bundled notes or synthetic QA data, inspect frames for personal text/filenames/history/secrets, and approve each image before copying it to `docs/screenshots/`. Local `.audit` screenshots remain private and ignored. Do not add broken image links or invented deployment/CI badges. The [submission guide](SUBMISSION_GUIDE.md) lists suggested frames, the video script, and final publication gates.

Use `python scripts/backup.py` in the project virtual environment for a private SQLite snapshot. Isolated QA can use a separate `DATABASE_URL` and Vite `STUDYFORGE_API_TARGET`, as described in the demo guide; never reset the main database to create a presentation narrative.

## Publishing and licensing

No public repository, hosting resource, demo video upload, or hackathon submission has been created. Provide the desired GitHub owner/name/visibility and approve publication/deployment separately; Codex can handle the commands without manual code edits. The current package includes only free/open-source development tools. A root project license is not yet selected; review dependency licensing, including PyMuPDF/AGPL obligations, before public distribution. Official hackathon eligibility, deadlines, exact NVIDIA/Nebius usage rules, and submission acceptance are unverified and listed in the checklist.

## Hosted storage and current status

`pyproject.toml`, `.python-version`, `vercel.json`, and `backend/app/vercel.py` prepare one native Vercel FastAPI project. Vercel installs runtime dependencies and runs the frontend build command; there is no hosted Uvicorn start command. `.vercelignore` and bundle exclusions keep private local artifacts out. API URLs are same-origin; no secret belongs in Vite variables.

Local development uses SQLite. Vercel requires a dedicated TLS PostgreSQL `DATABASE_URL`, `PUBLIC_DATABASE_ISOLATED=true`, `PUBLIC_DEMO=true`, `PUBLIC_COOKIE_SECURE=true`, `AI_PROVIDER=mock`, and `NEBIUS_INFERENCE_ENABLED=false`. Use only a fresh demo database; startup refuses unowned preexisting study data. Do not copy or migrate the owner's local database. See VERCEL_DEPLOYMENT.md for optional Crossref settings, free quotas, Hobby eligibility, and the complete live test checklist. The Render template remains historical and is not the current target.

Expiry is enforced on requests; physical cleanup waits for traffic on serverless hosting. Provider backups/retention and PostgreSQL allocation overhead are separate from application deletion/logical caps. No permanent storage, private multi-user product, OCR, malware sandbox, or verified cloud compatibility is claimed. No APK is produced. All work remains local until the owner approves pushing and deployment.

## PDF upload 503 patch (2026-10-18)

Replaced the warm-instance parser semaphore/multiprocessing bootstrap with a minimal supervised worker while preserving all public-demo limits, server-side isolation, expiry, and PostgreSQL storage behavior. Added regression coverage and safe diagnostics. Full evidence and activation checklist: [PDF_UPLOAD_FIX.md](PDF_UPLOAD_FIX.md). No new dependency or deployment environment variable is required. A new approved commit and redeployment are needed; the deployed fix and real Neon persistence are not yet verified.

Public upload size is now 4,194,304 bytes (4 MiB, labeled 4 MB). The complete multipart envelope is independently capped at 4,259,840 bytes, safely below Vercel's documented 4.5 MB body limit. Local mode keeps its existing 10 MiB limit. [10 MiB chunked-upload assessment](UPLOAD_LIMITS.md) describes a possible future design; chunked uploads are not implemented.
