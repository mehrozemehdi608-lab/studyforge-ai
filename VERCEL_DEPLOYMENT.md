# Vercel deployment preparation

## Optional Google login — prepared locally, not deployed

The existing deployment stays anonymous until explicitly approved and configured. `AUTH_MODE=disabled` is the default. [GOOGLE_AUTH_SETUP.md](GOOGLE_AUTH_SETUP.md) documents the server-side OAuth/OIDC implementation, additive migration, exact callback URI, credentials, free preview testing, and safe rollout/rollback. The existing safety variables below stay in place. When Google login is enabled, account records outlive login expiry; the one-hour anonymous retention text below describes **disabled-auth mode only**. No existing anonymous records are automatically claimed; Google mode preserves them. No live Google sign-in or production migration has been verified.

Prepared locally only. Do not click Deploy, create accounts, connect a database, or push changes until the owner approves. No Android APK, Render service, paid plan, or repository visibility change is required.

## Architecture and requirements

The application uses Vercel's native FastAPI integration. `pyproject.toml` selects Python 3.13 and `backend.app.vercel:app`; `vercel.json` builds React/Vite and sets a 60-second function ceiling. `app.frontend()` serves `frontend/dist` with a navigation fallback. CDN promotion is explicitly enabled for public static files; API routes and session checks remain in the function. This does not start a persistent Uvicorn server on Vercel. Do not reuse Render start commands, PORT settings, SQLite files, or background-worker assumptions.

Vercel currently supports Python 3.13, a standard 500 MB Python bundle, a 4.5 MB request/response ceiling, and Hobby memory/duration limits. The 4 MiB PDF cap fits with multipart overhead. The pinned PyMuPDF package is available as a Linux compatible wheel; wheel availability is not proof of successful function execution. Exclusion rules remove local/private data and test/dependency folders from uploads/bundles. The build must still be inspected on the actual platform.

**Required external storage: a fresh, dedicated PostgreSQL database, such as Neon Free.** Vercel scratch SQLite and in-memory sessions cannot support reliable cross-instance records. No accounts or database have been created. PostgreSQL support and database-backed isolation/budgets are implemented, but live Neon operation is pending. This is the smallest proposed free external service, not a claim that Vercel alone persists data.

The GitHub repository was verified private and personally owned during local preparation. Vercel Hobby restricts private organization repositories and commit-author ownership. Use the owner's own GitHub/Vercel account and verify that the no-reply commit address is recognized. Never make the repository public or upgrade to bypass an import restriction. Hobby is limited to eligible personal/noncommercial usage; confirm the teacher/hackathon demonstration fits the current terms and organizer rules. Stop if any provider asks for payment/card or a paid subscription.

## Steps after approval

1. Approve the reviewed source changes for a GitHub push. No private PDFs, database, backup, `.env`, runtime, or local logs belong in the repository or Vercel upload. `.vercelignore` supplements Git ignores. Do not use a blind upload of the workspace.
2. Create/log into a Vercel Hobby account and a Neon Free account, reviewing their terms personally. Create a dedicated empty database for this demo only. Select a region near the function. Do not add billing or paid resources. Confirm the live dashboard quotas; exhausted free quotas may suspend service.
3. Obtain Neon's PostgreSQL connection string using TLS (`sslmode=require`) and its pooled endpoint for serverless connections. Store it only in Vercel's server environment. SQLAlchemy normalizes `postgresql://` to the installed psycopg driver and disables local connection pooling. Do not paste the DSN into chat, README, source, Vite variables, screenshots, or recordings.
4. Import the existing private repository with the minimum GitHub permissions. Root Directory: repository root (leave blank). Framework Preset: FastAPI. Node: 24.x. Python: 3.13 from pyproject. Output Directory: leave the framework default; do not select frontend/dist as a standalone static-site deployment. Automatic deployment/production promotion should be disabled or held for explicit approval.
5. Build Command: `npm ci --prefix frontend && npm run build --prefix frontend`. Python runtime dependencies are installed by Vercel from pyproject. There is **no Start Command**. The framework entrypoint handles API requests; Vercel serves the frontend on the same origin.
6. Configure the environment table below for the selected Preview environment before the first build. Use a separate fresh demo database/branch for testing; do not use real local records. An isolated database is required because the app initializes its tables and sample notes. Startup refuses unowned preexisting document/quiz data.
7. Review configuration and approve one Preview deployment. Vercel may protect preview URLs behind its login; use approved viewer access for the teacher or explicitly review the public-access setting before sharing. This is independent of the GitHub repository's Private visibility. Do not disable protections or publish automatically.
8. Complete the live verification checklist. Only then approve a public production demonstration URL. Review quota dashboards, privacy notices, and final logs first. Keep the local demo and a recording as fallback. Never assume a local production build proves a working Vercel deployment.

## Server environment

| Variable | Value |
| --- | --- |
| `DATABASE_URL` | Dedicated TLS PostgreSQL DSN, secret, supplied by the approved free database account |
| `PUBLIC_DATABASE_ISOLATED` | `true` — confirms dedicated demo storage |
| `PUBLIC_DEMO` | `true` |
| `PUBLIC_COOKIE_SECURE` | `true` (never false on Vercel) |
| `AI_PROVIDER` | `mock` |
| `NEBIUS_INFERENCE_ENABLED` | `false` |
| `DISCOVER_RESEARCH_ENABLED` | `true`, or `false` for a fully offline-resource demonstration |
| `DISCOVER_YOUTUBE_ENABLED` | `false`; public mode always uses search links |
| `CROSSREF_MAILTO` | Optional real contact email in server configuration; blank uses public access |

Do not set FRONTEND_DIST, PYTHON_VERSION, PORT, NEBIUS_API_KEY, or YouTube keys for this deployment. VERCEL is supplied by the platform. No VITE-prefixed secret is allowed. Missing shared storage fails clearly; the application does not fall back to a local database on Vercel.

The public PDF cap is exactly 4,194,304 bytes (4 MiB, shown as 4 MB). The entire multipart body is capped at 4,259,840 bytes, including framing and all metadata, below a conservative 4,500,000-byte interpretation of Vercel's documented 4.5 MB ceiling. A 4 MiB file with normal browser framing fits; oversized metadata is rejected independently. The platform can reject larger malicious requests before Python runs. No Vercel setting can raise this request ceiling. The 20-page/100,000-character and worker/session/concurrency safeguards remain unchanged. No environment-variable change is needed for the 4 MiB patch; activation requires an approved commit/push and redeployment.

## Temporary data and limitations

Each visitor receives an opaque secure cookie; its hash and ownership records live in the shared database. Sessions expire one hour after creation. Refreshes and function restarts can retain progress because PostgreSQL is shared; closing/losing cookies or expiry loses access. Expired rows are removed on the next application request, not by a guaranteed minute-by-minute background job. Provider backups/retention are outside this logical expiry. Do not use sensitive personal lecture notes for a public demonstration.

Upload, global/visitor storage, parser, concurrency, and rate limits are documented in DEPLOYMENT_GUIDE.md. All original PDF binaries are discarded after extraction. There is no OCR, account recovery, hardened malware sandbox, or guarantee against distributed abuse. Busy/global-rate-limit errors are expected during simultaneous tests. Crossref can be unavailable or incomplete; YouTube videos are not retrieved without approved API access. MOCK is deterministic, not live NVIDIA inference.

### PDF worker patch and verification

The upload worker now starts `backend/app/services/pdf_worker.py` in a clean interpreter rather than using `multiprocessing.spawn` to bootstrap the hosting process again. `pdf_core.py` is deliberately independent of FastAPI, SQLAlchemy, and environment loading. Both files must be included with the Python source during deployment. No new dependencies or environment variables are required. A new approved Git commit and Vercel redeployment are needed to activate this patch; local tests do not change the deployed website.

The removed module-global parser semaphore was the only source of the reported exact `PDF processing is busy. Retry shortly.` response. Production logs are needed to establish why its permit remained occupied. Worker failures now have safe `X-StudyForge-Error-Code` headers and classified server logs; raw PDF text, credentials, stderr, and filesystem paths are not logged. See `PDF_UPLOAD_FIX.md` for evidence, tests, and remaining live checks. Do not treat a 403 response from deployment protection as an application upload result.

Neon/Vercel free quotas and availability can change. Creating an eligible free account is a remaining owner action. No permanent/always-on hosting is promised. A larger public student product requires stronger access controls, resource isolation, backup/retention design, and an appropriate service plan.

## Live preview verification

- `/api/health` succeeds; `/api/settings` reports MOCK/public demo.
- Refresh `/documents`, `/concepts`, `/source`, `/quiz`, `/analytics`, `/roadmap`, `/discover`, `/settings`; assets load, unknown API routes and missing assets return 404.
- Use two separate browser profiles. Upload a nonsensitive valid PDF in A; ensure B cannot list it or retrieve its concepts/quiz/topics/results by guessed ID. Verify attempts and analytics are separate even for the shared sample notes.
- Complete and reload a quiz, inspect source explanations and actual weak-topic recommendations. Repeat requests after cold starts; verify history remains on the shared database.
- Reject >4 MiB, >20 pages, too much extracted text, malformed, encrypted, and scanned PDFs. Confirm parser processes/timeouts work on the actual Linux runtime and failures do not reveal paths or DSNs.
- Reset A's sample progress with confirmation; preserve B's progress and A's uploaded-document attempts.
- Check Crossref live/cached labels, errors, and YouTube fallback links. No invented metadata or model calls.
- Inspect secure cookie flags, no-store responses, quotas, request sizes, logs, and session expiry. Check mobile/tablet/desktop tour and keyboard navigation.
- Record the actual deployed commit/URL and outcomes in AUDIT.md. Deployment success and NVIDIA/Nebius inference remain unverified until separately tested.

Sources: [native FastAPI integration](https://vercel.com/docs/frameworks/backend/fastapi), [Python runtime](https://vercel.com/docs/functions/runtimes/python), [function limits](https://vercel.com/docs/functions/limitations), [Git/Hobby restrictions](https://vercel.com/docs/git), [Hobby plan](https://vercel.com/docs/plans/hobby), [Neon Free](https://neon.com/docs/introduction/plans).
