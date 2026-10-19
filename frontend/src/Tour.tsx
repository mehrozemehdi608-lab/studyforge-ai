import { useEffect, useRef, useState } from "react";
import { useNavigate } from "react-router-dom";
import { ArrowRight, Compass } from "lucide-react";

export default function Tour({
  documentId,
  onClose,
  publicPreview = false,
  authenticated = false,
}: {
  documentId?: number;
  onClose: () => void;
  publicPreview?: boolean;
  authenticated?: boolean;
}) {
  const [step, setStep] = useState(0);
  const navigate = useNavigate();
  const heading = useRef<HTMLHeadingElement>(null);
  const suffix = documentId ? `?document=${documentId}` : "";
  const steps = [
    {
      path: "/documents" + suffix,
      title: "Start with your lecture notes",
      text: authenticated
        ? "Use the bundled notes or upload a nonsensitive text PDF (4 MB, 20 pages, 100,000 characters). Your notes and progress are linked to your account and remain after signing out. Keep your original notes; demonstration storage is limited."
        : publicPreview
          ? "Use the bundled notes or upload a nonsensitive text PDF (4 MB, 20 pages, 100,000 characters). Uploads and progress are isolated to your browser session and expire after one hour, or sooner on hosting restart."
          : "Upload a text-based PDF using Upload notes, or use the bundled Foundations of machine learning notes. Scanned PDFs need OCR. Expand the source text to inspect the evidence.",
    },
    {
      path: "/concepts" + suffix,
      title: "Explore grounded concepts",
      text: "Each definition has a page and source excerpt. Open Source page to inspect it, Practice topic to focus a quiz, or Discover Resources for another explanation. MOCK uses deterministic rules, not a language model.",
    },
    {
      path: "/quiz" + suffix,
      title: "Put understanding into practice",
      text: "Choose three questions and start practice. Select every answer, submit, then inspect the source explanations. This tour stays open while you use the page. Take your time; Next never submits answers for you.",
    },
    {
      path: "/analytics",
      title: "See your actual progress",
      text: "Completed attempts appear here with scores and topic-level results. Charts stay empty until a quiz is completed. Recent accuracy uses up to five answers per topic; lifetime results remain visible.",
    },
    {
      path: "/roadmap",
      title: "Know what to review next",
      text: "Topics below 70% recent accuracy are recommended with the reason and document context. Follow a recommendation back to concepts, focused practice, or Discover. Scoring is unchanged.",
    },
    {
      path: "/discover" + suffix,
      title: "Find another perspective",
      text: "Select a topic to look for relevant articles automatically, or open a YouTube search. Read why the topic was suggested and check the original source before using it. Article availability depends on the selected notes and resource service.",
    },
    {
      path: "/settings",
      title: "A transparent demonstration",
      text: "Settings lets you reset sample quiz progress while keeping uploaded notes and their quiz results. Open the short privacy notice for details about your workspace. You can replay this tour at any time.",
    },
  ];
  useEffect(() => {
    heading.current?.focus({ preventScroll: true });
  }, [step]);
  useEffect(() => {
    const escape = (event: KeyboardEvent) => {
      if (
        event.key === "Escape" &&
        !document.querySelector(
          '[aria-label="Toggle navigation"][aria-expanded="true"]',
        )
      )
        onClose();
    };
    document.addEventListener("keydown", escape);
    return () => document.removeEventListener("keydown", escape);
  }, [onClose]);
  function move(next: number) {
    setStep(next);
    navigate(steps[next].path);
  }
  return (
    <section className="guided-tour" aria-label="Guided walkthrough">
      <div className="tour-topline">
        <span className="eyebrow">
          <Compass size={15} /> YOUR QUICK TOUR
        </span>
        <span role="status">
          {step + 1} / {steps.length}
        </span>
        <button className="text-link" onClick={onClose}>
          Skip Tour
        </button>
      </div>
      <h2 ref={heading} tabIndex={-1}>
        {steps[step].title}
      </h2>
      <p>{steps[step].text}</p>
      <div className="tour-actions">
        <button
          className="button secondary"
          disabled={step === 0}
          onClick={() => move(step - 1)}
        >
          Back
        </button>
        <button
          className="button primary"
          onClick={() =>
            step === steps.length - 1 ? onClose() : move(step + 1)
          }
        >
          {step === steps.length - 1 ? "Finish tour" : "Next"}
          <ArrowRight size={15} />
        </button>
      </div>
      <small>
        You can use the page while following the tour. Escape also closes it.
      </small>
    </section>
  );
}
