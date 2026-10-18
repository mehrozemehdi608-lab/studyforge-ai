# PDF upload 503 investigation and patch

## Diagnosis and confidence

The exact reported message, `PDF processing is busy. Retry shortly.`, came exclusively from the module-global `_parser` semaphore in `backend/app/services/pdf.py`. The frontend displayed it unchanged. The database-backed write lease used a different message. This identifies the rejecting code path with high confidence; it does **not** establish why a production instance retained that permit.

The former worker used `multiprocessing.spawn`, which re-executes the hosting main module before entering the target. In a serverless bootstrap this can load the web application and its dependencies again. It then applied a 256 MiB address-space cap after that bootstrap. The reported 376 MB function memory makes this a plausible additional worker problem, but aggregate function memory is not proof of a child's address-space usage. The best-supported diagnosis is a fragile warm-instance concurrency/process lifecycle combined with an unnecessarily heavy worker bootstrap. Confidence in that production mechanism is moderate until function logs and a patched deployment are available.

Direct HTTP checks of the existing production settings/upload URLs returned 403 before an application response could be identified. Two attempted uploads used only a synthetic, nonsensitive fixture. No production 503 was reproduced, no private function logs were available, and no production database credentials were read. No successful live upload or live fix is claimed.

## Implemented patch

- Replace multiprocessing main-module bootstrap with a standalone Python worker. `pdf_core.py` contains the unchanged extraction rules without web/database imports; `pdf_worker.py` loads only the parser and core rules.
- Remove the process-global parser semaphore. Keep the existing atomic database write lease, global request admission, rate limits, storage budgets, session ownership, and expiry. Public mutations remain serialized across instances. Extend the lease to 75 seconds so it outlasts the configured 60-second function ceiling after abrupt termination.
- Preserve 4 MiB upload, 20-page, 100,000-character, ten-second wall, and Linux five-second CPU/256 MiB address-space limits. Linux limits apply before PyMuPDF loads. Windows enforces the wall timeout. Kill and reap timed-out workers. Cancelled upload handlers wait for bounded parser cleanup before releasing database admission.
- Send PDF bytes and JSON through anonymous pipes. Do not retain PDF binaries or use permanent storage. Do not pass database/API credentials into the parser environment. Suppress native parser stdout/stderr from protocol output and logs.
- Distinguish 408 timeouts, 413/415/422 input errors, 500 worker setup/crash/protocol errors, and 503 genuine capacity/admission failures. Add safe error-code headers and classified logs without raw exceptions, source text, or credentials.
- No dependencies, schema changes, production environment changes, or changes to scoring/provider behavior.

## Verification

Windows/Python 3.13 automated verification:

- Backend: 160 passed; optional real PostgreSQL persistence check is skipped when no dedicated test connection is supplied. Existing PostgreSQL SQL/JSONB compatibility checks pass. No live Neon round-trip was performed.
- Frontend: 44 passed, including separate timeout/setup/capacity/busy messages.
- TypeScript check and Vite production build: passed.
- Regression tests cover real multi-page extraction, encrypted/scanned/malformed/oversized PDFs, page/text limits, repeated and concurrent independent workers, timeouts and child cleanup, startup/resource/crash/protocol failures, credential filtering, and parent-main re-import prevention under synthetic Vercel environment flags.
- Public API test covers actual worker upload, persisted source/pages, concept grounding, correct quiz answers/explanations, refreshed documents/results, analytics, recommendations, and a second visitor's denied access. Concurrent endpoint test verifies genuine database-busy behavior and recovery.
- Browser: isolated local public-demo database; synthetic PDF uploaded successfully, source text and concepts inspected, quiz completed with an intentionally incorrect answer, page refreshed, saved analytics/history and weak-topic roadmap verified. API tests additionally verify a second visitor cannot access records. Browser proof is local/ignored under `.audit/upload-503-investigation/`.

A native Linux/Vercel runtime is not available locally. The worker is designed for Linux resource limits, but those limits, deployment bundling, and actual Neon persistence still require live verification. This patch is an improvement backed by local regression tests, not proof that every Vercel runtime restriction has been resolved.

## Activation after owner approval

1. Review and approve a new commit and push of the patch; no commit, push, or deployment has been made for this fix.
2. Approve a Vercel redeployment using the existing configuration. No new deployment environment variables are required. Include `pdf.py`, `pdf_core.py`, and `pdf_worker.py` together with the source.
3. Verify `/api/settings`, then repeat a small synthetic upload after cold and warm starts. Check classified PDF error codes in function logs if it fails; do not copy document text or secrets into reports.
4. Complete a quiz, refresh, and verify source/results on the shared Neon database in the same visitor session. Verify denial from a separate browser profile. Test genuine concurrent admission and recovery.
5. Keep MOCK enabled and inference disabled. No credentials or billing changes are needed by this patch.

For an approved dedicated PostgreSQL test database only, the optional test accepts `STUDYFORGE_TEST_POSTGRES_URL`. This is a local test-only setting, not a Vercel requirement. It uses a connection-local temporary table and rolls back its outer transaction; it never reads the production DATABASE_URL for testing.

References: [PyMuPDF multiprocessing guidance](https://pymupdf.readthedocs.io/en/latest/recipes-multiprocessing.html), [Vercel Python runtime](https://vercel.com/docs/functions/runtimes/python). PyMuPDF advises process isolation instead of running its parser concurrently on application threads. No claim is made that Vercel universally forbids multiprocessing.

## Files changed

- `backend/app/services/pdf.py`, `pdf_core.py`, `pdf_worker.py`: supervisor, shared extraction rules, minimal worker.
- `backend/app/routers/api.py`: cancellation-safe public parser await.
- `backend/app/services/public_demo.py`: lease duration aligned with the configured function ceiling.
- `backend/tests/test_pdf_worker.py`, `test_public_demo.py`: parser, lifecycle, concurrency, persistence, workflow and isolation regressions.
- `frontend/src/api.test.ts`: distinguish upload error responses.
- `PDF_UPLOAD_FIX.md`, `VERCEL_DEPLOYMENT.md`, `DEPLOYMENT_GUIDE.md`, `README.md`, `AUDIT.md`: investigation, verification, deployment notes.
