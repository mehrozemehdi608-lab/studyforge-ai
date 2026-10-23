import React, { useEffect, useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { api, post, type Doc } from "./api";
import { sourceLink, studyLink } from "./quiz";

export type QuestionType = "single_select" | "true_false" | "multi_select";
export type TypedAnswer =
  | { question_type: "single_select"; option_id: string }
  | { question_type: "true_false"; value: boolean }
  | { question_type: "multi_select"; option_ids: string[] };
export type AdvancedQuestion = {
  schema_version: 2;
  engine_version: string;
  id: string;
  kind: string;
  topic: string;
  prompt: string;
  page: number;
  difficulty: "easy" | "medium" | "hard" | "unrated";
} & (
  | { question_type: "true_false" }
  | {
      question_type: "single_select" | "multi_select";
      options: { id: string; text: string }[];
    }
);
export type AdvancedResult = {
  schema_version: 2;
  score: number;
  details: {
    question_id: string;
    topic: string;
    correct: boolean;
    selected: string;
    expected: string;
    explanation: string;
    page: number;
  }[];
};
export type AdvancedQuizData = {
  schema_version: 2;
  id: number;
  document_id: number;
  questions: AdvancedQuestion[];
  notice?: string;
  result?: AdvancedResult | null;
};
const labels: Record<QuestionType, string> = {
  single_select: "MCQ",
  true_false: "True/False",
  multi_select: "Multiple-answer",
};

export function answered(q: AdvancedQuestion, answer?: TypedAnswer) {
  if (!answer || answer.question_type !== q.question_type) return false;
  return (
    answer.question_type !== "multi_select" || answer.option_ids.length > 0
  );
}

export default function AdvancedQuiz({
  docs,
  onComplete,
}: {
  docs: Doc[];
  onComplete: () => Promise<void>;
}) {
  const location = useLocation(),
    navigate = useNavigate();
  const query = new URLSearchParams(location.search);
  const requested = Number(query.get("document"));
  const selected = requested > 0 ? requested : docs[0]?.id || 0;
  const topic = query.get("topic"),
    review = query.get("review");
  const [topics, setTopics] = useState<string[]>([]);
  const [available, setAvailable] = useState<string[]>([]);
  const [difficulty, setDifficulty] = useState("easy");
  const [types, setTypes] = useState<QuestionType[]>(["single_select"]);
  const [count, setCount] = useState(5);
  const [quiz, setQuiz] = useState<AdvancedQuizData | null>(null);
  const [answers, setAnswers] = useState<Record<string, TypedAnswer>>({});
  const [result, setResult] = useState<AdvancedResult | null>(null);
  const [loading, setLoading] = useState(false),
    [busy, setBusy] = useState(false);
  const [error, setError] = useState(""),
    [retry, setRetry] = useState(0);
  const [topicError, setTopicError] = useState(false);
  useEffect(() => {
    let live = true;
    setQuiz(null);
    setResult(null);
    setAnswers({});
    setError("");
    setAvailable([]);
    setTopics(topic ? [topic] : []);
    setTopicError(false);
    setLoading(!!selected || !!review);
    const request = review
      ? api<AdvancedQuizData>(`/v2/quizzes/${review}`)
      : selected
        ? api<string[]>(`/v2/quizzes/topics/${selected}`)
        : null;
    if (request)
      request
        .then((data) => {
          if (!live) return;
          if (review) {
            const q = data as AdvancedQuizData;
            setQuiz(q);
            setResult(q.result || null);
          } else setAvailable(data as string[]);
        })
        .catch((e: Error) => {
          if (live) {
            setError(e.message);
            setTopicError(true);
          }
        })
        .finally(() => {
          if (live) setLoading(false);
        });
    return () => {
      live = false;
    };
  }, [selected, topic, review, retry]);
  async function start() {
    setBusy(true);
    setError("");
    try {
      const q = await post<AdvancedQuizData>("/v2/quizzes", {
        document_id: selected,
        topics,
        count,
        difficulty,
        question_types: types,
      });
      setQuiz(q);
      setAnswers({});
      setResult(null);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function submit() {
    if (!quiz) return;
    setBusy(true);
    setError("");
    try {
      setResult(
        await post<AdvancedResult>(`/v2/quizzes/${quiz.id}/submit`, {
          schema_version: 2,
          answers,
        }),
      );
      await onComplete();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  function again() {
    setQuiz(null);
    setResult(null);
    setAnswers({});
    setError("");
    if (review)
      navigate(
        studyLink("/quiz", quiz?.document_id || selected) + "&engine=advanced",
      );
    else setRetry((v) => v + 1);
  }
  const doc = docs.find((d) => d.id === (quiz?.document_id || selected));
  return (
    <>
      <div className="page-heading">
        <div>
          <h1>Practice with your notes</h1>
          <p>
            Local, source-grounded rules. No language model or external
            inference.
          </p>
        </div>
      </div>
      {error && (
        <div className="error" role="alert">
          {error}
          {topicError && (
            <button
              className="button secondary"
              onClick={() => setRetry((v) => v + 1)}
            >
              Retry
            </button>
          )}
        </div>
      )}
      {loading ? (
        <div className="notice" role="status">
          Loading practice material…
        </div>
      ) : !quiz ? (
        <section className="panel quiz-setup">
          <span className="pill">ADVANCED LOCAL PRACTICE</span>
          <h2>Choose your practice</h2>
          <p>
            Weaker topics are prioritized, with fresh evidence and topic variety
            where available.
          </p>
          <fieldset className="quiz-fields" disabled={busy}>
            <label className="select-label">
              Document
              <select
                value={selected}
                onChange={(e) =>
                  navigate(
                    studyLink("/quiz", Number(e.target.value)) +
                      "&engine=advanced",
                  )
                }
              >
                {!docs.length && (
                  <option value={0}>Upload notes to begin</option>
                )}
                {docs.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.title}
                    {d.demo ? " · Sample" : ""}
                  </option>
                ))}
              </select>
            </label>
            <div className="advanced-controls">
              <label className="select-label">
                Difficulty
                <select
                  value={difficulty}
                  onChange={(e) => setDifficulty(e.target.value)}
                >
                  <option value="easy">Easy</option>
                  <option value="medium">Medium</option>
                  <option value="hard">Hard</option>
                </select>
              </label>
              <label className="select-label">
                Question count
                <select
                  value={count}
                  onChange={(e) => setCount(Number(e.target.value))}
                >
                  {[5, 10, 15, 20].map((n) => (
                    <option key={n} value={n}>
                      {n} questions
                    </option>
                  ))}
                </select>
              </label>
            </div>
            <p className="muted">
              Difficulty describes template complexity, not a calibrated measure
              of ability. Hard questions require explicit lists; the sample
              definitions support Easy and Medium.
            </p>
            <fieldset className="quiz-fields">
              <legend>Question types</legend>
              <div className="topic-choices">
                {(Object.keys(labels) as QuestionType[]).map((t) => (
                  <label key={t}>
                    <input
                      type="checkbox"
                      checked={types.includes(t)}
                      onChange={(e) =>
                        setTypes(
                          e.target.checked
                            ? [...types, t]
                            : types.filter((v) => v !== t),
                        )
                      }
                    />
                    {labels[t]}
                  </label>
                ))}
              </div>
            </fieldset>
            {!types.length && (
              <p className="notice">Select at least one question type.</p>
            )}
            <fieldset className="quiz-fields">
              <legend>Topics · Leave empty for all</legend>
              <div className="topic-choices">
                {available.map((t) => (
                  <label key={t}>
                    <input
                      type="checkbox"
                      checked={topics.includes(t)}
                      onChange={(e) =>
                        setTopics(
                          e.target.checked
                            ? [...topics, t]
                            : topics.filter((v) => v !== t),
                        )
                      }
                    />
                    {t}
                  </label>
                ))}
              </div>
            </fieldset>
            {topics.length > 0 && (
              <button className="text-link" onClick={() => setTopics([])}>
                Clear topic selection
              </button>
            )}
            {!available.length && !topicError && (
              <p className="notice">
                Not enough structured information for reliable questions. Use
                explicit definitions or lists such as “Examples includes: first;
                second; third.”
              </p>
            )}
            <p className="muted">
              Reliable question counts depend on your notes and settings. We
              return fewer questions rather than inventing evidence.
            </p>
            <button
              className="button primary"
              onClick={start}
              disabled={
                busy ||
                !selected ||
                !types.length ||
                !available.length ||
                topicError
              }
            >
              {busy ? "Preparing…" : "Start advanced practice"}
            </button>
          </fieldset>
        </section>
      ) : result ? (
        <>
          <section className="panel results">
            <span className="eyebrow">
              {review ? "SAVED QUIZ REVIEW" : "PRACTICE COMPLETE"} · LOCAL RULES
            </span>
            <h2>{result.score}%</h2>
            <p>
              {result.details.filter((d) => d.correct).length} of{" "}
              {result.details.length} correct · {doc?.title}. Your progress is
              saved.
            </p>
            <div className="button-row">
              <button className="button primary" onClick={again}>
                Practice again
              </button>
              <Link className="button secondary" to="/analytics">
                View analytics
              </Link>
              <Link className="button secondary" to="/roadmap">
                View roadmap
              </Link>
            </div>
          </section>
          {result.details.map((d, i) => (
            <section className="panel answer-review" key={d.question_id || i}>
              <span className={"tag " + (d.correct ? "green" : "amber")}>
                {d.correct ? "CORRECT" : "REVIEW THIS"}
              </span>
              <h3>{d.topic}</h3>
              <p>Your answer: {d.selected}</p>
              {!d.correct && <p>Expected: {d.expected}</p>}
              <div className="excerpt">
                <span>
                  SOURCE EXPLANATION · {doc?.title} · PAGE {d.page}
                </span>
                <blockquote>{d.explanation}</blockquote>
              </div>
              <div className="context-links">
                <Link
                  className="text-link"
                  to={sourceLink(quiz.document_id, d.page, d.topic)}
                >
                  Open source page
                </Link>
                <Link
                  className="text-link"
                  to={studyLink("/concepts", quiz.document_id, d.topic)}
                >
                  Review source concepts
                </Link>
                <Link
                  className="text-link"
                  to={studyLink("/discover", quiz.document_id, d.topic)}
                >
                  Discover Resources
                </Link>
              </div>
            </section>
          ))}
        </>
      ) : (
        <>
          {quiz.notice && (
            <div className="notice" role="status">
              {quiz.notice}
            </div>
          )}
          <div className="quiz-progress">
            <span>
              {quiz.questions.filter((q) => answered(q, answers[q.id])).length}{" "}
              of {quiz.questions.length} answered
            </span>
            <span>LOCAL RULES · {doc?.title}</span>
          </div>
          {quiz.questions.map((q, i) => (
            <section className="panel question" key={q.id}>
              <span className="eyebrow">
                QUESTION {i + 1} · {labels[q.question_type]} · {q.difficulty} ·
                SOURCE PAGE {q.page}
              </span>
              <h2>{q.prompt}</h2>
              {q.question_type === "multi_select" && (
                <p>
                  Select all that apply. All correct options and no incorrect
                  options are required; no partial credit.
                </p>
              )}
              <fieldset className="quiz-fields options" disabled={busy}>
                <legend className="sr-only">{q.prompt}</legend>
                {q.question_type === "true_false"
                  ? [true, false].map((value) => {
                      const a = answers[q.id],
                        checked =
                          a?.question_type === "true_false" &&
                          a.value === value;
                      return (
                        <label
                          key={String(value)}
                          className={checked ? "option selected" : "option"}
                        >
                          <input
                            type="radio"
                            name={q.id}
                            checked={checked}
                            onChange={() =>
                              setAnswers({
                                ...answers,
                                [q.id]: { question_type: "true_false", value },
                              })
                            }
                          />
                          {value ? "True" : "False"}
                        </label>
                      );
                    })
                  : q.options.map((option) => {
                      const a = answers[q.id],
                        checked =
                          a?.question_type === "single_select"
                            ? a.option_id === option.id
                            : a?.question_type === "multi_select" &&
                              a.option_ids.includes(option.id);
                      return (
                        <label
                          key={option.id}
                          className={checked ? "option selected" : "option"}
                        >
                          <input
                            type={
                              q.question_type === "multi_select"
                                ? "checkbox"
                                : "radio"
                            }
                            name={q.id}
                            checked={!!checked}
                            onChange={(e) => {
                              const answer: TypedAnswer =
                                q.question_type === "single_select"
                                  ? {
                                      question_type: "single_select",
                                      option_id: option.id,
                                    }
                                  : {
                                      question_type: "multi_select",
                                      option_ids: e.target.checked
                                        ? [
                                            ...(a?.question_type ===
                                            "multi_select"
                                              ? a.option_ids
                                              : []),
                                            option.id,
                                          ]
                                        : (a?.question_type === "multi_select"
                                            ? a.option_ids
                                            : []
                                          ).filter((id) => id !== option.id),
                                    };
                              setAnswers({ ...answers, [q.id]: answer });
                            }}
                          />
                          {option.text}
                        </label>
                      );
                    })}
              </fieldset>
            </section>
          ))}
          <div className="button-row">
            <button
              className="button primary"
              disabled={
                busy ||
                !quiz.questions.length ||
                !quiz.questions.every((q) => answered(q, answers[q.id]))
              }
              onClick={submit}
            >
              {busy ? "Saving…" : "Submit answers"}
            </button>
            <button
              className="button secondary"
              disabled={busy}
              onClick={again}
            >
              Change practice settings
            </button>
          </div>
        </>
      )}
    </>
  );
}
