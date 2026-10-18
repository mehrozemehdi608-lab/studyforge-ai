# StudyForge AI: 3-minute hackathon demo

Status: local MOCK demonstration. Real NVIDIA Nemotron / Nebius inference is **PENDING credits, approved configuration, and successful live testing**. Never describe deterministic content as model output or the optional provider as live-verified.

## Before presenting

- Start the existing backend and frontend using the README. Open http://127.0.0.1:5173.
- Keep `AI_PROVIDER=mock` and `NEBIUS_INFERENCE_ENABLED=false`. No API key is needed.
- Click **Start demo** on the welcome card, or **Start credential-free demo** after dismissing it. This selects the bundled notes and turns off external Discover lookups for this browser session. The DEMO MODE / MOCK banner must be visible.
- First-time visitors can choose **Take a quick tour**. Replay it using **Guided tour** in the header. Skip Tour, Finish tour, or Escape closes the guide; Exit demo leaves demo mode. Closing the tour leaves the demo mode active until explicitly exited.
- The seven-step walkthrough is interactive, nonmodal, keyboard accessible, and usable on mobile. Next changes the page but never uploads, answers, submits, resets, or generates scores. The current card can scroll on short screens. Use Back to revisit a step.
- Check that **Foundations of machine learning** is available. It has two source pages and eight explicit definitions, plus two heading candidates. Its quiz prompts are curated and its answer definitions are source text.
- Optional repeatable upload fixture: run `.\.venv\Scripts\python.exe scripts/browser_fixtures.py` from the project root. Choose `.audit/physics-notes.pdf` in the upload picker. It is a clearly generated test fixture, not a real lecture or external citation. The scanned fixture is available for error-path rehearsal.
- Rehearse once. Keep existing progress: a new attempt adds a real record, and neither demo entry nor the tour resets history. Do not use Reset demo progress on valuable existing history. For disposable rehearsal, use the separate QA database procedure in README.

## Timed presentation (180 seconds)

| Time | Action | Suggested narration |
| --- | --- | --- |
| 0:00–0:20 | Show the overview and DEMO MODE / MOCK banner. | “StudyForge turns lecture notes into a source-grounded study workflow. This demonstration runs locally without credentials. MOCK uses deterministic rules; real Nemotron inference is pending.” |
| 0:20–0:45 | Open My documents. Upload the prepared text PDF if desired, then select the bundled ML notes for the remaining demo. Expand extracted text. | “Text-based PDFs are validated and extracted page by page. Scanned or unreadable notes get a useful error. These bundled notes are curated demo material.” |
| 0:45–1:10 | Open concepts. Select Overfitting. Follow Source page 2, then return to concepts or focused practice. | “Every explicit definition includes its actual source excerpt and page. This reader shows extracted text; we do not retain original PDF binaries or reproduce their layout. Source, quiz, and resource links keep the topic context.” |
| 1:10–2:00 | Open Practice these notes for the sample, choose three questions, answer all, deliberately miss one, and submit. Inspect the expected answer and source explanation. | “Quiz answers are checked deterministically. This is an actual attempt, not seeded progress. Incorrect answers identify topics needing another review. Questions and answers remain available in history.” |
| 2:00–2:25 | Show the latest analytics entry and roadmap. Follow the weak-topic link. | “The recent window uses up to five answers per topic and document. Below 70% is weak. We explain the recent and lifetime evidence, and preserve earlier attempts. Existing history may influence which topic appears first.” |
| 2:25–2:45 | Open Discover for a weak topic. Click Find resources. Show the DEMO MODE notice and search links. | “Discover connects topics to educational videos and scholarly resources. Demo mode calls no resource APIs and invents no recommendations. Outside demo mode, optional Crossref metadata and YouTube integration show actual retrieved or cached metadata when configured and available.” |
| 2:45–3:00 | Open Settings, then finish with the roadmap or overview. | “All core study features work today in MOCK mode. The Nebius/NVIDIA provider has structured-output validation and offline HTTP tests, but real inference is pending. We will verify the approved model, grounding, errors, and costs only after credits are available.” |

## Reliable recovery

For a public URL, follow the visitor-isolated Vercel plan in [VERCEL_DEPLOYMENT.md](VERCEL_DEPLOYMENT.md), after approval and real preview verification. Upload only nonsensitive temporary notes within the public limits. Crossref is optional and YouTube uses search links. Never expose the personal database. See [SUBMISSION_GUIDE.md](SUBMISSION_GUIDE.md) for screenshots, video, and publication preparation.

- No internet: stay in demo mode; documents, concepts, quizzes, history, analytics, and the roadmap work locally. Search links need internet only if opened.
- No weak topics: point to existing lifetime/recent performance, then explain that an intentional incorrect answer may be offset by earlier attempts. Never fabricate or manually edit results to force a narrative.
- Source topic has no quiz: headings and ambiguous definitions are deliberately excluded. Use Practice these notes with the bundled definitions.
- Tour skipped: use Guided tour to replay; it never deletes study data.
- Scanned PDF rejected: show the message and switch to the bundled text notes. No OCR is claimed.
- Browser storage blocked: studying and the tour continue; welcome/demo preferences may not survive a reload.
- External failures outside demo mode: show the service notice and direct search link. A missing YouTube key is a setup state, not a generated recommendation.

## Claims to avoid

Do not claim live NVIDIA/Nebius inference, AI-generated demo quizzes, factual verification of research findings, guaranteed resource quality, peer review of all indexed works, OCR, original-PDF rendering, or a public production deployment. The configured future provider, mocked HTTP tests, and live model verification are distinct milestones.

## Current Vercel demonstration plan

The selected hosted target is Vercel Hobby with a dedicated shared free PostgreSQL database, pending approval and actual preview verification. Do not use the earlier Render/sample-only restrictions above as current instructions. The updated public demo supports visitor-isolated temporary PDFs and progress. Show the one-hour expiry notice, use a nonsensitive text PDF under 4 MiB/20 pages/100,000 characters, and show source excerpts and a genuine submitted attempt. Reset clears only this visitor's sample quizzes, preserving uploaded attempts until expiry.

In public mode Discover can query Crossref when enabled and available; use the actual live/cached/error label and explain that only the topic is sent. YouTube uses search links without invented video metadata. In a no-network rehearsal, disable Crossref and demonstrate the honest fallback. MOCK is deterministic and Nebius inference is disabled. The public preview must be tested in separate browser profiles before recording; no real Vercel success or NVIDIA inference may be claimed before verification. Record the supplied three-minute flow only after the final revision is checked, keeping keys/DSNs/private windows out of frames and audio. No recording or upload has been performed by this preparation task.
