# Final submission guide

This package is prepared locally. It is not published, deployed, registered, or submitted. Real NVIDIA Nemotron/Nebius inference is **PENDING**; the hackathon's model-use requirement is **NOT claimed fulfilled**.

## Owner decisions needed next (no coding)

1. Confirm the official organizer page/rules, eligibility, team registration, deadline/timezone, required NVIDIA/Nebius usage, video length, and submission fields. These are unverified; provide the official link so Codex can check them. Do not assume this project brief establishes eligibility.
2. Tell Codex the GitHub owner, desired repository name, visibility, and license choice after reviewing dependency obligations. No root project license is currently selected. Review PyMuPDF/AGPL obligations before public distribution; this guide is not legal advice.
3. Approve repository creation/publication separately. Codex can initialize Git, review/stage the source manifest, commit with the chosen identity, create the approved repository, and push only after approval. The local repository is connected to the owner’s private GitHub repository at https://github.com/mehrozemehdi608-lab/studyforge-ai. Source/history checks still apply before every newly approved push; repository visibility must remain Private.
4. Choose a recorded/local demonstration, or approve a disposable free public preview after reading DEPLOYMENT_GUIDE.md. No external account/service should be created without that approval.
5. Supply promotional credit/credential approval only when ready to authorize real inference. Do not paste keys into public documents, issue comments, video recordings, or frontend code.

## GitHub package

The prepared package contains application source, tests, lockfiles, CI workflow, `.env.example`, deployment template, and guides. It excludes personal PDFs, `.env` variants, databases/backups, caches, local runtimes, node_modules, build output, and `.audit` artifacts. Run `python scripts/release_check.py --history` using the project virtual environment to regenerate `.audit/release-audit.json`: it contains file hashes, a source manifest, redacted finding locations, ignore-rule checks, and Git-history status. It makes no network requests and never initializes this workspace's repository. Pattern scanning cannot prove absence of private text/images or all secrets. After a repository exists, scan all reachable history before pushing; fetch/review all intended branches with approval, and do not assume deleting a current file removes earlier commits. If any real credential is found, stop publication, revoke/rotate it with the owner, and decide safe history remediation before pushing.

Do not blindly use `git add .`. Review the source manifest and tracked list against the intended publication package. CI is prepared, not yet GitHub-verified. Check it on the eventual repository and verify the exact revision intended for submission. A README badge or public URL must not be fabricated before one exists.

## Screenshots

Capture only the bundled notes or disposable synthetic QA data. Keep personal lecture text, filenames, quiz history, API keys, browser autofill, and unrelated windows out of frames. Suggested images:

- Overview with honest real/empty metrics and MOCK/demo label.
- A concept with its exact source excerpt, page link, and focused study actions.
- Quiz feedback showing an actual intentional mistake and source explanation.
- Analytics/roadmap with reasons based on the actual attempt.
- Discover showing its DEMO search-link notice, or actual retrieved metadata only if live retrieval was legitimately run and labeled.
- Guided tour on desktop/mobile, with pending inference disclosure visible.

Local QA screenshots live in ignored `.audit/`; they are not automatically public assets. Review/approve each image before copying selected sanitized images into `docs/screenshots/` and linking them from README. Do not publish screenshots containing personal data just because the filename is allowlisted. GitHub renders relative Markdown images from that folder after reviewed publication.

## Demo video

Use the 180-second script in DEMO_GUIDE.md. Rehearse in MOCK demo mode, record at readable resolution, show one genuine completed attempt, and explain the source-based/adaptive workflow. Avoid claiming a new score proves earlier history was reset. Demo/tour entry never clears records. Keep a local recording as a fallback to cold starts or internet failures. Before uploading, review audio and frames for secrets/personal data, get team approval, check organizer video-length and visibility rules, and approve the specific destination. Codex has not uploaded or published a video.

## Project description draft

> StudyForge AI helps students turn text-based lecture PDFs into a connected study workflow: source-grounded concepts, practice quizzes, saved explanations, weak-topic analytics, a transparent learning roadmap, and relevant learning-resource discovery. The local application works without credentials using deterministic MOCK processing and curated demo notes. Optional NVIDIA Nemotron integration through Nebius Token Factory is implemented with structured-output and source validation, but real inference remains pending approval and successful testing. Optional resource APIs return retrieved metadata with provenance or honest search fallbacks. Public sample preview, if approved, uses visitor-isolated temporary uploads/progress, optional Crossref metadata, and disabled inference.

Adjust this description only to match verified behavior on the submitted revision. Do not describe MOCK as real model generation, indexed research as fact-checked, preview history as permanent/private, or configured integration as live-verified. No chatbot is part of this project.

## Honest feature status

| Feature | Current evidence | Credentials / remaining work |
| --- | --- | --- |
| PDF extraction, concepts, quizzes, adaptive analytics, source review | Implemented and locally tested in MOCK | No credentials; text PDFs only |
| Guided demo and tour | Implemented and tested | No credentials |
| Public same-origin serving and sample safeguards | Configured and tested locally | Actual hosting deployment requires approval and verification |
| Crossref scholarly metadata | Implemented; mocked tests and prior live public retrieval | No key for public access; availability/coverage vary |
| YouTube metadata | Implemented with mocked HTTP tests and no-key fallback | Optional approved free API key; real-key validation pending |
| NVIDIA Nemotron through Nebius | Provider and validation implemented; HTTP mocked | Credits, approved key/model, explicit inference approval, successful live tests pending |
| Hackathon NVIDIA/Nebius requirement, eligibility, deadlines | Unverified | Confirm with official organizer; do not mark fulfilled |
| GitHub / public site / video / submission | Prepared locally only | Owner choices, approvals, publication, and receipt verification pending |

## Final gate

Run the full backend/frontend suites, TypeScript/build, release scan, and a fresh local demonstration on the final revision. Check local data backups remain private and preserved. Confirm original docs/history were not replaced by QA results. Review the license and attribution package. Then, only after approval, publish the GitHub link, approved screenshots/video, and any public sample URL. Fill organizer fields from verified facts, review the final form, approve the actual submission, and save the organizer's receipt. No automated registration/submission is authorized by preparation alone.
