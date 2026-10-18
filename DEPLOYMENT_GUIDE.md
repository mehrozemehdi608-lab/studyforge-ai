# Deployment guide

Nothing has been deployed, no hosting account has been registered, and no paid resource has been created. Repository publication, service registration, and deployment need the owner's approval first.

## Recommended strategy

Use the local application plus a recorded three-minute demo for the reliable demonstration with persistent SQLite. If a public URL is required, use **one Render Free Python web service serving both the built React frontend and FastAPI**, in the restricted public sample-preview mode. This avoids a second host and cross-origin credentials/CORS problems. It is a disposable demonstration, not permanent student storage or a multi-user production service.

Render currently documents free web services with idle spin-down after 15 minutes, cold starts, usage limits, and an ephemeral filesystem. Persistent disks require a paid service. SQLite history can disappear on restart/redeploy/spin-down; do not promise permanent storage. Verify current plan availability in the dashboard before approving anything. Stop if the provider requests a paid plan, billing commitment, or credit card; the local demo remains the no-account fallback. [Official free-service limits](https://render.com/docs/free), [disk limitations](https://render.com/docs/disks).

A free static frontend host alone cannot run the Python API or preserve SQLite. GitHub Pages is therefore not a complete application deployment. Splitting frontend/backend adds CORS and API routing configuration without solving persistence. Hugging Face/other offers can change and are not assumed to provide permanent free storage. A tunnel exposes the running local machine and is not recommended for the personal database or as permanent hosting; no tunnel has been started.

## What is prepared

- `render.yaml`: explicit `plan: free`, one native Python service, no disk/database/add-on, auto-deploy off, health check `/api/health`, MOCK, inference off, external resource APIs off, separate `/tmp/studyforge-public-preview.db`, and built frontend serving.
- `FRONTEND_DIST`: opt-in static production bundle serving with SPA deep links; unknown API paths and missing assets remain 404. Only files within this directory can be served. Do not point it at the project root or a personal directory.
- `PUBLIC_DEMO=true`: shared temporary sample preview. Uploads, progress reset, inference preparation, and resource API calls are blocked server-side. Curated sample quizzes, explanations, analytics, roadmap, source text, tour, and search links work. The UI explains shared progress and disables upload/reset controls.
- Preview startup requires MOCK/inference off, an explicit separate SQLite file, and refuses a database containing uploaded documents. It never deletes rejected data. Do not copy personal databases or history into a public service.
- Basic global write throttling (30 API writes/minute/process) and a quiz-session cap around 1,000 constrain casual abuse. These are not authentication, per-visitor isolation, distributed rate limiting, or a security certification. Anonymous quiz history/answers are shared and may be inspected by other visitors. Use only nonsensitive sample data.
- `.github/workflows/checks.yml`: test/build/release-scan checks for a future repository; it has not run on GitHub yet.

## Rehearse production serving locally (no account)

From the project root run `.\scripts\preview.ps1`. The helper builds the frontend, uses a separate `.audit/public-preview.db`, sets safe preview variables for this process, and serves on `http://127.0.0.1:8002`. Your normal app on 5173/8000 remains separate. Ctrl+C ends the preview and restores shell environment settings. Local preview data remains in that separate file, unlike ephemeral cloud storage; the helper never deletes it. Do not use it for personal uploads, which are disabled.

Alternatively build with `npm run build --prefix frontend`, then run from `backend/` with `FRONTEND_DIST=../frontend/dist` and Uvicorn on localhost. `PUBLIC_DEMO=false` preserves the complete private local workflow including uploads/reset, but that mode must not be exposed to untrusted visitors. It has no authentication or user isolation.

## Render steps — only after explicit approval

1. Approve the repository owner/name/visibility and license decision. Publish only the reviewed source manifest; never publish `.env`, databases, PDFs, backups, runtimes, or dependency/build folders.
2. Approve creating a free Render account/service. Connecting GitHub permissions and service terms require the owner's review. If no free option is available without payment, stop.
3. Connect the approved repository and import `render.yaml`, or create a Python Web Service with the same settings. Keep the repository root as root directory. Check **Free** explicitly; no persistent disk, managed database, GPU, add-on, or paid plan is needed. Do not create a second service for the frontend.
4. Review the exact commands: build `pip install -r backend/requirements.lock.txt && npm ci --prefix frontend && npm run build --prefix frontend`; start `cd backend && python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT --workers 1`. The host provides PORT; the repository does not hardcode a public address.
5. Confirm environment values: `PYTHON_VERSION=3.13.9`, `NODE_VERSION=24`, `AI_PROVIDER=mock`, `NEBIUS_INFERENCE_ENABLED=false`, `PUBLIC_DEMO=true`, `FRONTEND_DIST=../frontend/dist`, `DATABASE_URL=sqlite:////tmp/studyforge-public-preview.db`, both `DISCOVER_*_ENABLED=false`. Do not add keys or copy the local `.env`.
6. Review the preview limitations and source package one final time, then approve the first deployment. `autoDeployTrigger: off` prevents subsequent automatic deploys; it does not stop initial service creation from deploying. Do not import the blueprint as an experiment without deployment approval.
7. Wait for the build and health check. Cloud execution has not been tested during this task; a successful local build does not guarantee hosting compatibility. Review build/runtime versions or native wheel issues if they arise, without switching to paid resources.
8. Use the actual URL assigned by Render; no project URL is invented here. Check `/api/health`, the overview, source-page and quiz deep-link refreshes, a completed sample quiz, analytics, guided tour, and Discover search links. Confirm upload/reset buttons and corresponding API requests are blocked. Confirm there are no keys or personal files in browser responses/source.
9. Mark the public site as a shared, temporary demo. Open it before judging to allow cold-start time, but do not use automated keep-alive tricks. Keep a local recording available if hosting is asleep/unavailable.
10. After the event, delete the service only when the owner authorizes it. No demo history on free ephemeral storage should be treated as a backup.

Blueprint syntax is based on the [official specification](https://render.com/docs/blueprint-spec). Verify it in the provider dashboard before creation; no provider-side validation or deployment occurred. Runtime configuration references: [Python](https://render.com/docs/python-version), [Node](https://render.com/docs/node-version).

## SQLite, uploads, CORS, and secrets

The local app stores extracted text and quiz results in SQLite, not original PDF binaries. The backup helper creates local study snapshots and excludes external resource-cache rows. Backups are private and ignored. Never upload the user's existing SQLite file to a public demo.

The browser always calls relative `/api` URLs. Vite development proxies requests; the production bundle is served by FastAPI on the same origin. No broad CORS middleware or frontend API key is needed. If a future split deployment is chosen, explicitly design the API base URL, allow only exact trusted origins, and retest uploads/deep links/preflight. Do not add `*` CORS as a workaround or treat CORS as authentication.

PDF validation (10 MB/200 pages/2 million extracted characters) remains available locally. Public preview intentionally disables arbitrary PDF processing and private uploads rather than claiming parser isolation or per-user storage. A real public student product needs authentication, private per-user storage, upload isolation/resource controls, retention policy, and a suitable durable database. Those are separate future work, not hidden free-host guarantees.

Keys stay server-side and out of Git/Vite/browser forms/logs. Public preview does not use them. Live Nebius/NVIDIA inference remains pending credits, exact model/account verification, and approval; it must not be enabled just to make a deployment pass. Scholarly and YouTube services have their own quotas, rights, and availability limits even outside preview mode.
