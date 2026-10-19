# StudyForge AI hackathon readiness checklist

Prepared for the Nebius × NVIDIA Global AI Hackathon 2026 project brief. This checklist is a project readiness record, not confirmation of organizer eligibility, deadlines, or submission acceptance.

## Implemented locally

- [x] React/TypeScript/Vite interface with the existing dark navy/purple identity and responsive navigation.
- [x] Text-PDF validation and extraction; useful scanned, encrypted, oversized, and unreadable-file errors.
- [x] Document library, source excerpts, and page-by-page extracted-text reader.
- [x] Deterministic MOCK concepts, curated sample prompts, and source-definition quizzes.
- [x] Quiz submission, explanations, saved review, and document-specific adaptive performance.
- [x] Progress analytics and transparent learning roadmap; scoring calculations unchanged.
- [x] Contextual links between concepts, source pages, practice, and Discover; weak-topic indicators.
- [x] Optional guided walkthrough with Skip Tour, replay, Back/Next, keyboard dismissal, and mobile layout.
- [x] Clearly labeled demo session using sample notes; no credentials, resource API lookups, or fake results required.
- [x] Optional YouTube and Crossref discovery with metadata validation, attribution, caching, failure notices, and search fallbacks.
- [x] Modular Nebius provider with JSON Schema validation, conservative source grounding, explicit inference enablement, and mocked HTTP coverage.
- [x] Secrets remain server-side; `.env`, databases, logs, dependencies, caches, and local QA artifacts are ignored by Git.
- [x] Existing study records preserved; presentation QA uses a separate SQLite copy.
- [x] Windows setup, automated tests, production build, README, and practical three-minute demo guide.

## Real NVIDIA / Nebius inference — PENDING

- [ ] Receive promotional credits and confirm approval to spend them.
- [ ] Obtain approved Token Factory credentials without exposing them in code, logs, browser forms, recordings, or submissions.
- [ ] Verify the exact available NVIDIA Nemotron model ID, endpoint, JSON Schema support, and token/context limits for the approved account.
- [ ] Explicitly approve enabling inference, then configure the backend; do not enable it during this preparation phase.
- [ ] Successfully run and document real concept extraction and four-option quiz preparation on approved nonsensitive notes.
- [ ] Verify actual latency, grounding rejection, model behavior, authentication/quota errors, and cost before calling the integration live-verified.
- [ ] Confirm the organizer's required use of NVIDIA/Nebius technology is met. MOCK-only operation may not satisfy that requirement; this has not been verified against official rules.

**Current inference status: implemented and tested offline, NOT live-verified. No real inference requests have been made during this preparation.**

## Submission preparations still to complete

- [ ] Verify official hackathon rules, eligibility, deadlines/timezone, team registration, judging criteria, and required deliverables directly with the organizer.
- [ ] Verify official naming, logo/brand permissions, and any required attribution before publishing a branded submission.
- [ ] Decide the submission repository and visibility; this local workspace does not by itself establish a submitted/public repository.
- [ ] Review licensing, including PyMuPDF's AGPL obligations, before distributing the application.
- [ ] Record the three-minute demo and rehearse a no-internet fallback. Keep all credentials, personal documents, and unrelated windows out of the recording.
- [ ] Prepare a short problem/solution description, architecture diagram, screenshots, team credits, limitations, and exact implementation status.
- [ ] Run the final checks on the exact submitted version and verify a clean Windows setup using the dependency lockfiles.
- [ ] If publishing beyond localhost, complete authentication, upload isolation, resource controls, privacy, deployment, and external API policy/branding reviews. The current app is a single-user local development application.
- [ ] Confirm optional YouTube quota/key restrictions if live videos will be demonstrated. A key is not required for the credential-free demo.
- [ ] Review the actual submission package to exclude `.env`, databases/backups, private PDFs, local runtimes, node_modules, test caches, and logs.
- [ ] Submit through the organizer's required channel and verify receipt. No submission has been performed by this task.

## Known limitations to disclose

No OCR, original-PDF file retention/layout viewer, chatbot, broad semantic fact verification, or live-verified Nemotron inference. MOCK is deterministic. NEBIUS validation currently permits extractive definition matching rather than arbitrary semantic questions. Research discovery validates returned metadata, not findings or peer review; services may be unavailable, quota-limited, incomplete, or link to paywalled content. Demo sessions add real quiz attempts to local history and never erase prior progress.


## Current verification evidence

- 114 backend tests and 38 frontend tests pass; TypeScript checks and the production build pass (release preparation).
- Desktop and 390px mobile browser workflows verified, including the guided tour, source context, real quiz submissions in an isolated QA database, upload/scanned rejection, analytics, recommendations, and offline demo discovery.
- Original local document, quiz, and AI-material rows compared with a pre-change SQLite backup and preserved exactly.
- Current server provider is MOCK, with real inference explicitly disabled. No real Nebius/NVIDIA requests were made.
- No Git repository currently exists in this workspace. The release scanner verifies ignore rules and creates a reviewed-source manifest; no tracked files or Git history exist to inspect. Repository creation, publication, final human privacy review, and submission remain pending approval.
- One non-blocking Starlette TestClient deprecation warning remains. This is not evidence of live model compatibility or organizer acceptance.

## Release preparation

- [x] Expanded private-artifact ignores, placeholder-only environment example, source/secret heuristic checks, and future GitHub CI workflow.
- [x] Production SPA serving and isolated sample-only public-preview mode; original local functionality retained.
- [x] Public uploads/reset/inference/resource APIs blocked, shared-history warnings, basic write throttling and session cap.
- [x] Documented no-account local rehearsal and optional free Render deployment with explicit ephemeral-storage limitations; no external deployment performed.
- [x] Prepared README, DEPLOYMENT_GUIDE.md, SUBMISSION_GUIDE.md, and three-minute demonstration instructions.
- [ ] Approve repository owner/name/visibility and licensing; publish only reviewed source.
- [ ] Approve optional hosting account and deployment, then verify the actual cloud runtime and public URL.
- [ ] Verify official organizer rules and eligibility; live NVIDIA/Nebius inference requirement remains unfulfilled until successfully tested.

## Vercel preparation update — 18 October 2026

- [x] Native Python 3.13/FastAPI entrypoint and same-origin Vite frontend prepared; no Render or APK deployment selected.
- [x] Visitor-isolated temporary documents, quizzes, analytics, adaptive evidence, and sample reset; secure hashed-cookie sessions.
- [x] Bounded uploads, disposable parser, expiry cleanup, and database-backed global write budget.
- [x] Optional PostgreSQL support and free external database alternative documented; Vercel refuses scratch SQLite.
- [x] GitHub repository verified private and personally owned; no visibility change or push performed during this phase.
- [ ] Approve reviewed GitHub changes and a Vercel Hobby/Neon Free account/database/preview setup.
- [ ] Verify live PostgreSQL, Linux parser controls, Vercel packaging/CDN/deep links, cookies, quota behavior, and two-browser isolation before public demonstration.
- [ ] Confirm Hobby/noncommercial eligibility, official hackathon rules, licensing, and team/submission details.
- [ ] Record the final three-minute video from the verified revision; no video has been recorded or uploaded in this phase.
- [ ] NVIDIA/Nebius live inference remains PENDING. Mock HTTP tests do not fulfill the model requirement.

Earlier verification/deployment notes above are historical. Use VERCEL_DEPLOYMENT.md and the newest AUDIT.md entry for current evidence and blockers.
