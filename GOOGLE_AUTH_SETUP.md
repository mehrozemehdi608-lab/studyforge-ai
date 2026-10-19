# Google login and student workspaces

**Implemented and tested locally; live Google sign-in remains unverified.** On 2026-10-19 the owner approved the initial code commit/push with `AUTH_MODE=disabled`; authentication activation remains a separate approval. No production credentials, Vercel settings, or repository visibility are modified by this release. Startup creates the additive account tables on an approved deployment. `AUTH_MODE=disabled` is the default, so the existing public demo continues unchanged. Google login does not enable NVIDIA/Nebius inference.

## Architecture

- Server-side OAuth 2.0 authorization code flow with OpenID Connect, Authlib 1.9.1, PKCE S256, state, and nonce. Only `openid email profile` are requested. No Gmail, Drive, password, offline access, or refresh token.
- Google identity tokens are verified with Google's HTTPS JWKS and RS256 signatures. Issuer, audience, authorized party when present, expiry, issued-at, nonce, verified email, and claim types are checked. An included access-token hash is verified. Provider tokens are discarded, never placed in browser storage or saved in the database.
- Returning identities are matched by **Google `sub`**, never by email or display name. Profile responses omit the Google subject and other users' information. Profile images are accepted only from HTTPS `googleusercontent.com` hosts; absent/failed images use initials.
- Opaque 256-bit cookies with only token hashes stored server-side. HTTPS cookies use `__Host-`, Secure, HttpOnly, SameSite=Lax, Path=/ and no Domain. HTTP cookies are permitted only for localhost development; Vercel requires HTTPS. Lax allows the top-level Google callback.
- Login expires after **7 days by default**, configurable from 1–30 days; there is no silent sliding renewal. Each login rotates the browser session and CSRF secret. Sign-out revokes the server record. Up to five active sessions per account, 200 active login sessions globally, 200 accounts, and 200 pending OAuth flows. Pending flows expire after ten minutes and are single-use/browser-bound. Sign-in starts have a shared database limit of 30 per minute.
- All workspace API routes enforce server-side account access, including documents, concepts, quiz topics, answers/reviews, analytics, Discover, and sample reset. Health and auth bootstrap/start/callback are public; API documentation is protected. The HTML shell/assets contain no private records; React checks the session before mounting the workspace and routes unauthenticated users to `/login`.
- Mutations require the exact configured Origin plus a session-bound `X-CSRF-Token`; cross-site mutations are rejected. Same-origin fetches send cookies; tokens are not stored in localStorage. The frontend clears workspace state on sign-out/401 and rechecks on tab focus/visibility changes. Callback destinations are fixed and do not use arbitrary `next` URLs or forwarded hosts.

## Database migration and existing records

Four additive tables are defined in `backend/app/models.py` and created idempotently by `backend/app/migrations.py` at startup:

| Table | Purpose |
| --- | --- |
| `account_users` | Internal random ID, unique Google subject, name, email, optional picture URL, creation and last-login timestamps |
| `login_sessions` | Hashed opaque token, account ID, CSRF secret, absolute expiry |
| `oauth_flows` | Hashed state/browser binding, short-lived nonce and PKCE verifier, expiry |
| `account_records` | Account ownership of each document/quiz, separate from anonymous ownership |

The existing PostgreSQL startup advisory lock serializes schema setup. Authentication writes use another transaction advisory lock; existing upload leases and rate budgets remain. A separate sign-in rate row uses the existing `demo_budget` table. **No existing table or column is dropped or rewritten.** Back up Neon before any approved deployment and rehearse against an isolated Neon branch, not personal data.

Existing anonymous documents, attempts, and ownership records are preserved and are not automatically assigned to Google accounts. Anonymous expiry cleanup pauses in Google mode to avoid deleting them during this transition. Accounts see the shared sample document plus their own new records. Account study records are independent of login lifetime and remain after sign-out/expiry; expired credentials and public metadata caches are cleaned. No anonymous-to-account transfer mechanism is implemented. Turning authentication off is not a migration/import mechanism.

All public safeguards remain: 4 MiB file + 64 KiB multipart allowance, 20 pages, 100,000 extracted characters, supervised PDF worker/timeouts, bounded admissions, shared database write lease/rate limits, global 100 documents/1,000 quizzes, 24 MiB logical data budget and 32 MiB SQLite rehearsal budget. Each account is limited to three uploads and 50 quiz records (including reset sample quiz rows). Persistent records can fill these quotas: this phase has no general document deletion, self-service account deletion, or automatic account-data retention policy. Contact the owner for deletion; do not raise caps without a storage review. Original PDF binaries are discarded after extraction; source text/pages live in PostgreSQL.

## Exact redirect URIs

Production on the existing domain:

```text
https://studyforge-ai-virid.vercel.app/api/auth/google/callback
```

Local development through the existing Vite API proxy:

```text
http://127.0.0.1:5173/api/auth/google/callback
```

`AUTH_APP_ORIGIN` must exactly match the browser origin. Use `127.0.0.1` consistently; `localhost` is a different origin. Do not append a trailing slash to the callback URI. Production and preview use separate registered callback URIs; wildcard Vercel preview redirects are not supported. A stable preview URL and isolated Neon branch are recommended.

## Google Cloud configuration (owner actions, no secrets in chat)

1. Sign in to [Google Cloud Console](https://console.cloud.google.com/) and create/select a project for StudyForge. No paid Google API, billing account, service account, or Google Workspace subscription is required for basic Google sign-in. Do not enable Gmail/Drive APIs.
2. Open **Google Auth platform**. If prompted, choose **Get started**. In **Branding**, set the app name to StudyForge AI, choose a support email and developer contact email. Keep branding truthful. Do not upload a logo or add app-domain URLs you cannot verify just to bypass a warning.
3. In **Audience**, select **External** for a normal personal Google account and keep **Testing** initially. Add your own test email and the teacher's authorized test email where the console offers test-user management. Organization-only/Internal apps require an eligible Google Workspace organization and exclude ordinary external accounts. Console access rules for basic-identity-only apps may differ; verify with the intended account rather than assume a test-user list is an application allowlist.
4. In **Data Access**, request only the identity scopes corresponding to `openid`, `email` (userinfo.email), and `profile` (userinfo.profile). Do not add sensitive/restricted scopes. The server itself requests exactly `openid email profile`.
5. In **Clients**, create an **OAuth client ID**, application type **Web application**, named e.g. StudyForge server. Under **Authorized redirect URIs**, add the exact production URI above and, if needed, the local URI. **Authorized JavaScript origins can be left empty**: this app uses a server redirect flow, not the JavaScript Google Identity Services SDK. Save.
6. Copy the generated client ID and client secret directly into the appropriate Vercel **server environment variables**, or the ignored local backend `.env`. Never paste them into chat, a Git commit, a screenshot, a VITE variable, or a demo recording. A client secret is not a service-account JSON key. Separate development/production OAuth clients are preferable.
7. Before enabling public sign-in, review Google's consent/branding/domain policies. Google may require verified app domains, a public privacy policy/home page and brand verification depending on publishing/branding settings. You control a Vercel project subdomain, not the parent `vercel.app`; do not claim ownership of that parent. If the console rejects domain/verification setup, leave production authentication disabled and resolve it with Google/Vercel or an owner-controlled domain. This implementation does not promise that Google will approve shared-domain branding or production publishing.
8. Approve and test a preview first. Open it in a normal supported browser, not an embedded OAuth webview if Google blocks it. Select an authorized test Google account, return to `/`, refresh, upload a nonsensitive PDF, practice and view analytics, then sign out. Verify an incognito/second Google account cannot access those IDs. Test returning login and expiry. Google live sign-in is **pending until this succeeds**.

Official guidance: [Google OIDC](https://developers.google.com/identity/openid-connect/openid-connect), [web server OAuth and exact redirect matching](https://developers.google.com/identity/protocols/oauth2/web-server), [OAuth policies](https://developers.google.com/identity/protocols/oauth2/policies), [branding/domain requirements](https://support.google.com/cloud/answer/15549049), [production policy compliance](https://developers.google.com/identity/protocols/oauth2/production-readiness/policy-compliance). Console labels and approval requirements may change.

## Vercel server environment

Add these only when approved and ready to test; **do not change production now**.

| Exact key | Value for Google login |
| --- | --- |
| `AUTH_MODE` | `google` to require login; `disabled` preserves the current anonymous demo |
| `AUTH_APP_ORIGIN` | `https://studyforge-ai-virid.vercel.app` (preview must use its own registered stable origin) |
| `GOOGLE_CLIENT_ID` | The actual Web application OAuth client ID, entered privately in Vercel |
| `GOOGLE_CLIENT_SECRET` | The actual matching client secret, entered privately in Vercel |
| `AUTH_SESSION_DAYS` | `7` (optional; default 7, range 1–30) |

There is **no additional session-signing secret**: random server-managed sessions are hashed in the shared database. No authentication environment variable belongs in `VITE_*` or frontend code.

Keep the existing hosted safety settings unchanged:

| Exact key | Safe hosted setting |
| --- | --- |
| `DATABASE_URL` | `<existing-dedicated-Neon-pooled-PostgreSQL-connection-string-with-TLS>` — private, never copy local SQLite or a personal database |
| `PUBLIC_DATABASE_ISOLATED` | `true` |
| `PUBLIC_DEMO` | `true` — retains hosted resource safeguards; authenticated UI no longer calls progress temporary |
| `PUBLIC_COOKIE_SECURE` | `true` |
| `AI_PROVIDER` | `mock` |
| `NEBIUS_INFERENCE_ENABLED` | `false` |
| `DISCOVER_RESEARCH_ENABLED` | `true`, or `false` for no live research requests |
| `DISCOVER_YOUTUBE_ENABLED` | `false` — search links continue without a key |
| `CROSSREF_MAILTO` | Optional real contact email, or omit |

Neon's pooled `postgresql://` (or `postgres://`) DSN is accepted and normalized to `postgresql+psycopg://`; TLS/query parameters are preserved. Do not change an already-working DSN for authentication. Vercel sets `VERCEL`; do not add `PORT`, frontend secrets or paid services. Environment changes affect a subsequent approved deployment, not the existing deployment retroactively.

## Local verification without Google credentials

The default disabled mode runs without Google accounts or keys. Automated tests mock HTTP token/JWKS responses and sign test tokens with generated RSA keys; there is no production fake-login route. Run from the existing workspace:

```powershell
Set-Location backend
..\.venv\Scripts\python.exe -m pip install -r requirements.lock.txt
..\.venv\Scripts\python.exe -m pytest -q
Set-Location ../frontend
npm test -- --testTimeout=15000
npm run build
```

To preview the unavailable-login screen without any credentials, use process-only `AUTH_MODE=google` plus a **separate** SQLite rehearsal `DATABASE_URL` and MOCK settings, and run the existing backend/Vite workflow. The login button is disabled and protected APIs fail closed; no Google calls occur. Never enable Google mode against `backend/studyforge.db`. Live login requires privately configured credentials and the registered localhost URI.

## Approval and rollout checklist

1. Review the uncommitted code/tests and this guide. Current public deployment remains unchanged.
2. Owner backs up the existing dedicated Neon demo database; create an isolated free preview branch if allowed by account quotas. Do not point preview at live data.
3. Configure Google and server-side **Preview** environment privately; approve code push/preview deployment separately. Startup applies only additive tables under a schema lock. No public account claims anonymous data.
4. Verify real Google login, both accounts' ownership, returning sessions, expiry/logout, upload worker, API no-store headers, same-origin CSRF and desktop/mobile UI on that preview. Review platform logs without logging callback query strings, OAuth tokens, cookies, database DSNs, or PDF text.
5. Resolve any Google domain/branding/privacy requirements and review Neon retention/backups/free quotas. Add a public privacy/deletion policy appropriate to real students before broader release. Google Testing mode is not an enforced server-side email allowlist; restrict audience operationally until ready.
6. Only after explicit approval, configure production auth variables and deploy the reviewed commit. Confirm exact production callback and HTTPS cookie flags. Keep the repository private. No production actions were performed by this implementation.
7. Rollback: retain the account tables/data; set `AUTH_MODE=disabled` only through an approved deployment with `PUBLIC_DEMO=true` still enabled. Anonymous public sessions remain isolated and cannot claim account-owned rows. **Never serve hosted data with both authentication and public isolation disabled.** Previously existing expired anonymous records may again be cleaned by their original TTL policy; back them up before rollback if retention is needed.

## Remaining limits

Live Google/Neon migration/callback behavior has not been verified in production; SQLite/mock HTTP testing is not that evidence. Free Vercel/Neon quotas, cold starts, network failures, and Google account/consent restrictions still apply. This is a bounded demonstration, not hardened high-scale identity infrastructure. Shared global sign-in/upload limits can reject simultaneous visitors or be exhausted by abuse; there is no CAPTCHA, paid WAF, account administration UI or self-service data deletion. JWT public keys are cached per instance for up to five minutes; a newly rotated unknown signing key can require retry after cache expiry. Sessions are revoked on sign-out; already in-flight requests are not canceled. No guarantee is made for unlimited storage or indefinite provider retention. No NVIDIA/Nebius inference was enabled or verified.
