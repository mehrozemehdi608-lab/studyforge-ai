# Public PDF limits and 10 MiB feasibility

## Implemented 4 MiB change

The public UI labels the file allowance as 4 MB, following the application's existing binary-byte convention. The exact file cap is 4,194,304 bytes (4 MiB). Frontend validation, route validation, the supervising parser, and the standalone worker agree on this limit. The backend shares the limit through dependency-free `pdf_core.py`, which the standalone worker can import without bootstrapping the web application.

Multipart bodies have a separate total cap of 4 MiB + 64 KiB = 4,259,840 bytes. This includes boundaries, filenames, part headers, and extra fields. Even if Vercel interprets its documented 4.5 MB in decimal bytes, 240,160 bytes of headroom remain. Oversized multipart metadata causes 413 independently of the file size. The middleware counts actual received bytes even without Content-Length and rejects a chunk before copying it into the accumulation buffer if it would exceed the cap. Arbitrary clients can still send a larger request that Vercel rejects before application code executes; the guarantee concerns bodies accepted by this application.

The 20-page and 100,000-character extraction limits, ten-second parser wall timeout, Linux CPU/memory limits, database-backed admission, storage budgets, visitor ownership, and one-hour expiry are unchanged. Local mode still allows 10 MiB files with its existing local extraction limits. No schema, dependencies, provider configuration, or production settings changed. No larger-upload endpoints or retained binary storage were introduced.

## 10 MiB via the existing Vercel + Neon PostgreSQL architecture

**Assessment: technically feasible as a separate, substantial feature for a tightly restricted demo; not recommended for the current hackathon demonstration.** This is an engineering inference from the request-size ceiling and existing shared PostgreSQL architecture, not a deployed or benchmarked implementation.

Splitting one HTTP request into transport chunks does not evade Vercel's total request-body cap. A working design needs separate bounded HTTP requests (for example, ten binary requests of at most 1 MiB each), followed by a small finalization request. The function would retrieve the chunks directly from PostgreSQL and reassemble them internally; the browser must never send the assembled 10 MiB PDF back in a final request.

The current architecture has no shared chunk store. Instance memory and local scratch files cannot reliably bridge different invocations/instances. Without adding another service, chunks could live as BYTEA rows in ordinary shared PostgreSQL tables with explicit expiration. PostgreSQL TEMP tables are unsuitable: they belong to a database connection, and this app uses short-lived serverless connections/NullPool and potentially Neon transaction pooling. This would introduce temporary *binary retention* in the database, changing today's text-only retention model and requiring an explicit privacy/storage review. These changes have not been implemented.

A secure future design would require:

- Server-issued random upload IDs owned by the existing hashed visitor session. Enforce ownership at every initialize, chunk, status, finalize, and abort endpoint. A guessed ID must not disclose existence/content. Preserve secure cookies, origin checks, and server-side expiry.
- An atomic database reservation for the entire declared upload before accepting its first chunk. Include all reserved/stored bytes in the global storage budget, plus per-visitor pending-upload/count limits. Do not trust client-reported sizes; enforce per-chunk and total received bytes, exact chunk indices/counts, and an absolute 10 MiB cap.
- Short upload expiry bounded by the visitor's one-hour expiry, cleanup of abandoned/rejected uploads, and transactional race protection. Check expiration before every operation. No guaranteed physical deletion deadline can be promised by opportunistic cleanup or provider backups.
- Unique (upload, chunk-index) constraints, idempotent same-content retries, server-computed integrity hashes, and rejection of conflicting chunks. Atomic state transitions and idempotent finalization must prevent duplicate documents or simultaneous parsing. Never hold the existing global write lease across the student's whole multi-request upload; retain per-request admission and use persisted reservations/states between requests.
- Bounded internal reassembly, a separately approved parser byte cap, and the existing page/text/CPU/memory/wall-time safeguards. Persist only validated extracted pages/text as visitor-owned documents, then remove chunk rows; failure/abort must release reservations safely. No binary download/public URL is necessary.
- Tests for cross-visitor access, index/length/hash abuse, replay, conflicting retries, expiry during upload/finalization, cancellation, concurrent instances, failed cleanup, storage exhaustion, database outages, and idempotent completion. Actual Vercel/Linux/Neon tests would be required.

## Trade-offs and free-tier limitations

- The application's current 24 MiB logical payload budget is much smaller than Neon's account quota. Two pending 10 MiB PDFs would consume most of it before existing notes, quizzes, and caches. The current accounting does not include chunk rows because there are none; simply adding a table would bypass that protection. Reservations and payload accounting would need redesign rather than silently increasing limits.
- BYTEA avoids base64 expansion, but PostgreSQL still incurs transaction/WAL, indexes, dead-row/vacuum, restore-history and network overhead. Logical deletion does not immediately shrink allocation or erase provider backups. A user expecting no PDF-binary retention would need a revised notice.
- At least twelve mutation requests (initialize, ten chunks, finalize) replace one upload. The current global 30-mutations/minute budget and serial write admission would restrict throughput and compete with quiz submissions. Interrupted uploads need retries/resume/abort UI and bounded retry/backoff. Slow networks or a database cold start can outlive a short anonymous session/upload reservation.
- Ten MiB file size does not imply more useful study content: the 20-page/100,000-character limits still apply. Reassembly, duplicate memory copies, the parser's 256 MiB address-space/CPU budget, ten-second parser timeout, 35-second application deadline, and configured 60-second function ceiling remain potential rejection points. File-size acceptance cannot guarantee a complex PDF will parse.
- Vercel's body ceiling applies to each request and response. Never return assembled PDFs or oversized status payloads through an API response. Chunks increase invocation, bandwidth, and database compute usage. Anonymous visitors can deliberately exhaust reservations or quota; ownership is not identity verification, and shared-demo caps remain necessary.
- Current Neon documentation lists Free allowances of 1 GB PostgreSQL storage/project, 100 CU-hours/project/month, and 5 GB public transfer/project/month. Exhausted compute/transfer can suspend service; storage exhaustion can fail writes. These values are not a promise about an existing account's entitlements; check its dashboard. No upgrade, new account, paid storage, or object-storage integration is proposed here.

## Recommendation and activation

Ship the simpler 4 MiB path after review and approval; use nonsensitive sample PDFs and keep the local demo/recording as fallback. For a rare larger PDF, use a smaller text-focused export for the public demo, or the existing trusted local 10 MiB mode. If 10 MiB public uploads become essential, approve a separate reservation/chunk-retention design and resource/abuse test plan first. Do not implement partial chunk support or relax current safeguards.

The 4 MiB code is local only until an approved commit/push and redeployment. No environment-variable changes are needed. Verify an actual near-limit upload and normal multipart framing on Vercel after deployment, then confirm source extraction, ownership, quiz results, and refresh persistence. A local build does not prove live transport/runtime compatibility.

Sources checked for this assessment: [Vercel function limits](https://vercel.com/docs/functions/limitations), [Vercel payload-size error](https://vercel.com/docs/errors/function_payload_too_large), and [Neon plan limits](https://neon.com/docs/introduction/plans). Provider quotas and runtime behavior can change.

## Local verification and changed files

- Backend: 168 passed, 1 skipped (dedicated live PostgreSQL test not configured). Frontend: 47 passed. TypeScript and Vite production build passed.
- New tests accept valid PDFs above the former limit, one byte below 4 MiB, and exactly 4 MiB through actual multipart parsing and the isolated worker. One byte over the file cap is rejected before PDF processing.
- Actual multipart bodies at 4,259,840 bytes succeed; one byte more fails. Multi-message bodies without Content-Length enforce the same envelope limit. Frontend tests accept the new boundary and reject oversized files before transmission.
- Existing page/text, parser timeout/resource, cancellation/concurrency, ownership, expiry, reset, quiz, analytics, and source-grounding tests remain green. Local tests do not verify the new limit on deployed Vercel/Neon.

Changed files:

- Backend: `backend/app/routers/api.py`, `backend/app/services/pdf.py`, `pdf_core.py`, `pdf_worker.py`, `public_demo.py`.
- Backend tests: `backend/tests/test_upload_limits.py`, `test_pdf_worker.py`, `test_public_demo.py`.
- Frontend: `frontend/src/App.tsx`, `Tour.tsx`, `tour.test.tsx`.
- Documentation: `README.md`, `DEPLOYMENT_GUIDE.md`, `VERCEL_DEPLOYMENT.md`, `DEMO_GUIDE.md`, `PDF_UPLOAD_FIX.md`, `UPLOAD_LIMITS.md`.
