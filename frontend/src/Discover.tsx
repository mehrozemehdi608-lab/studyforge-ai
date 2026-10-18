import { useContext, useEffect, useRef, useState } from "react";
import { DemoContext } from "./demo";
import { studyLink } from "./quiz";
import { Link, useNavigate, useLocation } from "react-router-dom";
import {
  ArrowUpRight,
  BookOpen,
  Compass,
  Youtube,
  FileSearch,
  Target,
} from "lucide-react";
import { api, post, type Doc } from "./api";

export type DiscoverTopic = {
  topic: string;
  reason: string;
  weak: boolean;
  recent_accuracy: number | null;
};
type Topics = { document_id: number; topics: DiscoverTopic[]; notice: string };
type Section<T> = {
  items: T[];
  status: "live" | "cached" | "setup" | "disabled" | "unavailable";
  notice: string;
  search_url: string;
  fetched_at: string | null;
};
type Video = {
  id: string;
  title: string;
  channel: string;
  thumbnail: string | null;
  view_count: number | null;
  url: string;
};
type Paper = {
  title: string;
  authors: string[];
  year: number;
  doi: string;
  url: string;
  abstract: string | null;
  resource_type: string;
  source: string;
};
export type DiscoverResult = {
  document_id: number;
  topic: string;
  reason: string;
  youtube: Section<Video>;
  research: Section<Paper>;
};
function External({
  href,
  children,
  className = "text-link",
}: {
  href: string;
  children: React.ReactNode;
  className?: string;
}) {
  return (
    <a
      href={href}
      className={className}
      target="_blank"
      rel="noopener noreferrer"
    >
      {children}
      <ArrowUpRight size={15} aria-hidden="true" />
    </a>
  );
}
export default function Discover({ docs }: { docs: Doc[] }) {
  const demo = useContext(DemoContext);
  const navigate = useNavigate(),
    location = useLocation();
  const query = new URLSearchParams(location.search);
  const requested = Number(query.get("document"));
  const documentId = requested > 0 ? requested : docs[0]?.id || 0;
  const requestedTopic = query.get("topic");
  const [choices, setChoices] = useState<Topics | null>(null);
  const [loading, setLoading] = useState(false),
    [busy, setBusy] = useState(false);
  const [error, setError] = useState(""),
    [result, setResult] = useState<DiscoverResult | null>(null);
  const [version, setVersion] = useState(0);
  const [researchVersion, setResearchVersion] = useState(0);
  const [researchError, setResearchError] = useState(false);
  const request = useRef(0);
  const current =
    choices?.topics.find((t) => t.topic === requestedTopic) ||
    (!requestedTopic ? choices?.topics[0] : undefined);
  const topic = current?.topic || "";
  const youtubeLink =
    "https://www.youtube.com/results?search_query=" +
    encodeURIComponent(topic + " lecture tutorial");
  useEffect(() => {
    let live = true;
    setChoices(null);
    setError("");
    setLoading(!!documentId);
    if (documentId)
      api<Topics>(`/discover/topics?document_id=${documentId}`)
        .then((value) => {
          if (live) setChoices(value);
        })
        .catch(() => {
          if (live) setError("Could not load topics. Please try again.");
        })
        .finally(() => {
          if (live) setLoading(false);
        });
    return () => {
      live = false;
    };
  }, [documentId, version]);
  useEffect(() => {
    const sequence = ++request.current;
    setResult(null);
    setResearchError(false);
    setBusy(!!topic);
    if (topic && choices?.document_id === documentId) {
      void post<DiscoverResult>("/discover/search", {
        document_id: documentId,
        topic,
        ...(demo ? { demo: true } : {}),
      })
        .then((value) => {
          if (sequence !== request.current) return;
          if (
            value.document_id !== documentId ||
            value.topic !== topic ||
            !value.research ||
            !Array.isArray(value.research.items)
          )
            throw new Error("Mismatched research response");
          setResult(value);
        })
        .catch(() => {
          if (sequence === request.current) setResearchError(true);
        })
        .finally(() => {
          if (sequence === request.current) setBusy(false);
        });
    } else {
      setBusy(false);
    }
    return () => {
      request.current += 1;
    };
  }, [documentId, topic, demo, choices?.document_id, researchVersion]);
  // Only display verified backend results for the active document and topic.
  const research =
    result?.document_id === documentId && result.topic === topic
      ? result.research
      : null;
  const papers =
    research?.items.filter((paper) => {
      try {
        const url = new URL(paper.url);
        return (
          !!paper.title.trim() &&
          url.protocol === "https:" &&
          !url.username &&
          !url.password
        );
      } catch {
        return false;
      }
    }) || [];
  const researchUnavailable =
    researchError ||
    (!!research && !["live", "cached"].includes(research.status));
  return (
    <>
      <div className="page-heading">
        <div>
          <div className="eyebrow">STUDYFORGE DISCOVER</div>
          <h1>A fresh perspective on your next topic</h1>
          <p>
            Explore educational videos and scholarly sources, guided by your
            learning progress.
          </p>
          {demo && (
            <p className="demo-copy">
              DEMO MODE · Explore sample notes and topic searches.
            </p>
          )}
        </div>
        <span className="discover-emblem">
          <Compass size={29} />
        </span>
      </div>
      {!docs.length ? (
        <div className="empty panel">
          <BookOpen size={34} />
          <h3>Your notes are the starting point</h3>
          <p>
            Upload lecture notes or select bundled demo notes to discover
            resources.
          </p>
          <Link to="/documents" className="button primary">
            Open document library
          </Link>
        </div>
      ) : (
        <>
          <section className="panel discover-hero">
            <div>
              <span className="eyebrow">FOLLOW YOUR CURIOSITY</span>
              <h2>One topic. A few useful places to begin.</h2>
              <p>
                Weak topics appear first. Search sends only the selected topic
                to optional resource services, never your PDF text or quiz
                history.
              </p>
            </div>
            <label className="select-label">
              Lecture notes
              <select
                value={documentId}
                onChange={(e) =>
                  navigate(`/discover?document=${e.target.value}`)
                }
              >
                {docs.map((d) => (
                  <option key={d.id} value={d.id}>
                    {d.demo ? "[DEMO] " : ""}
                    {d.title}
                  </option>
                ))}
              </select>
            </label>
          </section>
          {loading && (
            <div className="notice" role="status">
              Finding topics in your notes…
            </div>
          )}
          {error && (
            <div className="error" role="alert">
              {error}
              <button
                className="button secondary"
                onClick={() => setVersion((v) => v + 1)}
              >
                Reload topics
              </button>
            </div>
          )}
          {choices?.notice && (
            <div className="notice">
              Some topics are unavailable. Review the source concepts and try again.{" "}
              <Link
                className="text-link"
                to={`/concepts?document=${documentId}`}
              >
                Open concepts
              </Link>
            </div>
          )}
          {!loading && choices && !choices.topics.length && (
            <div className="empty panel">
              <FileSearch size={32} />
              <h3>No source topics available yet</h3>
              <p>
                Use notes with explicit headings or definitions, or prepare
                their concepts first.
              </p>
              <Link
                to={`/concepts?document=${documentId}`}
                className="text-link"
              >
                Explore source concepts
              </Link>
            </div>
          )}
          {!!choices?.topics.length && (
            <div className="discover-layout">
              <aside
                className="panel discover-topics"
                aria-label="Discover topics"
              >
                <div className="section-title">
                  <h3>Your topics</h3>
                  <span className="tag">{choices.topics.length}</span>
                </div>
                <p>Suggested by StudyForge’s deterministic study rules.</p>
                <div className="discover-topic-list">
                  {choices.topics.map((t) => (
                    <button
                      key={t.topic}
                      className={
                        topic === t.topic
                          ? "discover-topic active"
                          : "discover-topic"
                      }
                      aria-pressed={topic === t.topic}
                      onClick={() =>
                        navigate(
                          `/discover?document=${documentId}&topic=${encodeURIComponent(t.topic)}`,
                        )
                      }
                    >
                      <span>{t.topic}</span>
                      <small>
                        {t.weak
                          ? "REVIEW NEXT"
                          : t.recent_accuracy === null
                            ? "BUILD YOUR BASELINE"
                            : "REINFORCE"}
                      </small>
                    </button>
                  ))}
                </div>
              </aside>
              <div className="discover-content">
                {current ? (
                  <>
                    <section className="panel discover-selection">
                      <span className="eyebrow">
                        {current.weak
                          ? "A LITTLE EXTRA FOCUS"
                          : "YOUR EXPLORATION"}
                      </span>
                      <h2>{topic}</h2>
                      <div className="discover-reason">
                        <Target size={18} />
                        <p>{current.reason}</p>
                      </div>
                      <div className="context-links">
                        <Link
                          className="text-link"
                          to={studyLink("/concepts", documentId, topic)}
                        >
                          Review source concepts
                        </Link>
                        <Link
                          className="text-link"
                          to={studyLink("/quiz", documentId, topic)}
                        >
                          Practice topic
                        </Link>
                      </div>
                    </section>
                    <section
                      className="panel discover-section discover-youtube"
                      aria-label="YouTube video resources"
                    >
                      <h3>
                        <Youtube size={21} aria-hidden="true" /> YouTube Videos
                      </h3>
                      <p>
                        Find relevant YouTube videos to better understand{" "}
                        {topic}.
                      </p>
                      <External
                        href={youtubeLink}
                        className="button secondary youtube-search"
                      >
                        Search YouTube
                      </External>
                    </section>
                    <section
                      className="panel discover-section discover-research"
                      aria-label="Scholarly research resources"
                      aria-busy={busy || (!research && !researchError)}
                    >
                      <h3>
                        <BookOpen size={21} aria-hidden="true" /> Research
                        Resources
                      </h3>
                      {busy || (!research && !researchError) ? (
                        <p role="status">Finding articles…</p>
                      ) : researchUnavailable ? (
                        <div className="research-retry">
                          <p role="alert">
                            Research search is unavailable right now. Please try
                            again.
                          </p>
                          <button
                            className="button secondary"
                            onClick={() => setResearchVersion((v) => v + 1)}
                          >
                            Try again
                          </button>
                        </div>
                      ) : papers.length ? (
                        <ul className="research-links">
                          {papers.map((paper) => (
                            <li key={paper.doi}>
                              <External href={paper.url}>
                                {paper.title}
                              </External>
                            </li>
                          ))}
                        </ul>
                      ) : (
                        <p>No results found.</p>
                      )}
                    </section>
                  </>
                ) : (
                  <div className="notice">
                    Choose a topic from this document to discover relevant
                    resources.
                  </div>
                )}
              </div>
            </div>
          )}
        </>
      )}
    </>
  );
}
