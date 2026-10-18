# Deployment guide — Vercel target

The owner selected Vercel, replacing the earlier Render plan. No Vercel/Neon account, deployment, API credential, or external database has been created. GitHub remains private. No APK is involved.

## Recommended architecture

One Vercel Hobby project runs the existing FastAPI application through the native Python runtime. The React/Vite build is served on the same origin through FastAPI's documented frontend/CDN integration. Relative `/api` requests remain unchanged; no broad CORS configuration or second frontend host is needed.

**Vercel Hobby alone cannot reliably provide this application's uploaded-document/session/history persistence.** A `/tmp` SQLite file is private to a function instance, ephemeral, and not shared across scale-out. This app deliberately refuses SQLite when VERCEL is set. It does not silently substitute mock history or disable uploads.

The smallest prepared alternative is **a dedicated Neon Free PostgreSQL database**, shared by function instances. It needs a separate free account and a server-side DATABASE_URL, but no Nebius key or paid database. Account creation, current free-tier terms, quotas, and the actual PostgreSQL deployment require approval and live verification. Do not connect the personal local database or a production student database. If no external database is approved, keep the complete application local; this Vercel configuration is not ready to deploy with all features.

See [VERCEL_DEPLOYMENT.md](VERCEL_DEPLOYMENT.md) for exact settings and verification steps. The existing Render template is historical, not the selected deployment plan.

## Temporary visitor data

Public demo mode uses a random 256-bit opaque cookie, stored only as a SHA-256 hash on the server. HTTPS cookies are Secure, HttpOnly, SameSite=Strict, Path=/ with a one-hour maximum lifetime. There are no paid authentication services. A lost/stolen cookie is a lost/stolen anonymous capability; this is not an account recovery system.

Documents and quizzes have separate server-side ownership records. Every public document list, source/concept lookup, quiz lookup/submission, adaptive calculation, analytics/history, Discover topic selection, and sample reset is scoped to the current visitor. Only the original nonsensitive bundled sample notes are shared. Reset retires only the current visitor's sample quizzes; uploaded notes/results remain until expiry.

The session expires one hour after creation, without sliding renewal. Expired data is inaccessible when the next request resolves the session. Cleanup removes expired owned rows opportunistically on requests; local rehearsal also has a periodic cleanup task. Vercel does not rely on background timers, shutdown hooks, or cron for authorization. If no traffic arrives, physical deletion waits for the next request; backups/provider retention are separate from application TTL. Session state is shared in PostgreSQL, not in process memory.

## Resource limits

- Public uploads: text-based PDFs, 4 MiB, 20 pages, 100,000 extracted characters. No original PDF binary is retained after parsing. Local mode retains its existing 10 MiB/200-page/2-million-character limits.
- Multipart/request envelope is bounded before parsing (4 MiB + 64 KiB = 4,259,840 bytes for upload; 32 KiB for other mutations). The file cap is 4,194,304 bytes (shown as 4 MB in the UI). The complete accepted body stays below even 4,500,000 bytes, leaving 240,160 bytes of headroom against Vercel's documented 4.5 MB ceiling. Multipart boundaries, filenames, fields, and part headers all count. An unusually large envelope is rejected even if the PDF itself fits. Body reading times out after 15 seconds; streamed bodies without Content-Length receive the same cap.
- PDF extraction uses a minimal standalone Python interpreter with a 10-second wall timeout; Linux applies a five-second CPU and 256 MiB address-space limit before loading PyMuPDF. Windows enforces the wall timeout. PDF bytes and results use pipes; no PDF file is retained. The worker does not re-import the ASGI entrypoint or inherit database/API credentials. A database-backed lease serializes public mutations across instances; there is no warm-instance parser semaphore.
- A 75-second expiring database lease bounds concurrent public writes, outlasts the configured 60-second Vercel function ceiling, and recovers after a terminated function. Thirty public mutations per fixed minute globally; excess requests receive 429/Retry-After. Genuine admission/capacity failures receive 503; parser timeouts receive 408, invalid PDFs receive 413/415/422, and worker setup/protocol failures receive 500. This intentionally favors a small teacher/judge demonstration over high concurrency.
- Up to 200 live sessions, three uploaded documents and 50 quiz records per visitor; at most 100 total documents (including sample) and 1,000 quiz records. Retired quiz IDs count until expiry.
- 24 MiB logical stored document/quiz/cache payload budget, 100 retained metadata-cache entries. Local disposable SQLite is additionally capped at 32 MiB. PostgreSQL allocation, indexes, dead tuples, and provider backups are not included in the logical budget; monitor the provider's free quota. No paid persistent disk or object store is configured.
- Cross-site browser mutation requests are rejected; API responses are no-store and sanitize storage/memory failures. Schema initialization and session creation use PostgreSQL transaction advisory locks for cross-instance races. The public write lease is persisted in the database; process-local locks are supplementary only.

These are bounded demo protections, not a parser sandbox or a promise against determined denial of service. Use nonsensitive demonstration PDFs. Free function limits, database/network failures, cookie theft, shared computers, XSS introduced by future changes, and provider retention remain risks. Do not expose local-development mode publicly.

## Discover and AI

Public mode permits optional Crossref lookups after Find resources, with cached typed metadata, outbound timeouts, and service error notices. Only the selected topic is sent; the UI states this. Public mode always uses YouTube search links, even if a key exists. Demo mode locally can still disable all external lookups. No references, video metadata, progress, or citations are fabricated.

MOCK must be selected and NEBIUS_INFERENCE_ENABLED=false. Real inference remains pending approval, credits/model configuration, and successful testing. Source checks and mocked tests do not fulfill the hackathon's model requirement.

## Current evidence and remaining gates

Local automated and browser evidence is recorded in AUDIT.md. Native entrypoint/CDN metadata, Python imports, SQL compilation, API/SPA routes, and the frontend production build can be checked locally. Real Vercel packaging, CDN promotion, Linux parser resource limits, Neon PostgreSQL behavior, proxy cookies, cold starts, and free quotas still need an approved preview deployment. No cloud success is claimed.

Official references: [Vercel FastAPI](https://vercel.com/docs/frameworks/backend/fastapi), [Python runtime](https://vercel.com/docs/functions/runtimes/python), [function limits](https://vercel.com/docs/functions/limitations), [Hobby](https://vercel.com/docs/plans/hobby), [Neon Free plans](https://neon.com/docs/introduction/plans).
