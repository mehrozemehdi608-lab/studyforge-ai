import { useContext, useEffect, useRef, useState } from "react";
import { DemoContext } from "./demo";
import { studyLink } from "./quiz";
import { Link, useNavigate, useLocation } from "react-router-dom";
import {
  ArrowUpRight,
  BookOpen,
  Compass,
  Search,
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
function Provenance({ section }: { section: Section<unknown> }) {
  return (
    <div className="resource-provenance">
      <span className="tag">
        {section.status === "live"
          ? "LIVE RETRIEVAL"
          : section.status === "cached"
            ? "CACHED RETRIEVAL"
            : section.status.toUpperCase()}
      </span>
      {section.fetched_at && (
        <small>Retrieved {new Date(section.fetched_at).toLocaleString()}</small>
      )}
      <p role={section.status === "unavailable" ? "alert" : undefined}>
        {section.notice}
      </p>
    </div>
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
  const request = useRef(0);
  const current =
    choices?.topics.find((t) => t.topic === requestedTopic) ||
    (!requestedTopic ? choices?.topics[0] : undefined);
  const topic = current?.topic || "";
  const youtubeLink =
    "https://www.youtube.com/results?search_query=" +
    encodeURIComponent(topic + " lecture tutorial");
  const researchLink =
    "https://search.crossref.org/?q=" + encodeURIComponent(topic);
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
        .catch((e) => {
          if (live) setError(e.message);
        })
        .finally(() => {
          if (live) setLoading(false);
        });
    return () => {
      live = false;
    };
  }, [documentId, version]);
  useEffect(() => {
    request.current += 1;
    setResult(null);
    setBusy(false);
    return () => {
      request.current += 1;
    };
  }, [documentId, topic, demo]);
  async function search() {
    const sequence = ++request.current;
    setBusy(true);
    setError("");
    try {
      const value = await post<DiscoverResult>("/discover/search", {
        document_id: documentId,
        topic,
        ...(demo ? { demo: true } : {}),
      });
      if (sequence === request.current) setResult(value);
    } catch (e) {
      if (sequence === request.current) setError((e as Error).message);
    } finally {
      if (sequence === request.current) setBusy(false);
    }
  }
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
              DEMO MODE · Search links only. No external resource API requests.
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
                disabled={busy}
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
              {choices.notice}{" "}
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
                      disabled={busy}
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
                      <button
                        className="button primary"
                        disabled={busy || loading}
                        onClick={() => void search()}
                      >
                        <Search size={17} />
                        {busy
                          ? "Searching resources…"
                          : result
                            ? "Check resources again"
                            : "Find resources"}
                      </button>
                      <small>
                        Up to three candidates per source. Cached results are
                        reused for 24 hours.
                      </small>
                    </section>
                    {busy && (
                      <div className="notice" role="status">
                        Checking available resource services…
                      </div>
                    )}
                    <section
                      className="panel discover-section"
                      aria-label="YouTube video resources"
                    >
                      <div className="section-title">
                        <h3>
                          <Youtube size={21} /> YouTube videos
                        </h3>
                        <External href={youtubeLink}>Search YouTube</External>
                      </div>
                      <p>
                        StudyForge sorts topic matches before popularity. This
                        ordering is ours; view counts and metadata come from
                        YouTube. Candidates are not quality endorsements.
                      </p>
                      {result ? (
                        <>
                          <Provenance section={result.youtube} />
                          <div className="resource-videos">
                            {result.youtube.items.map((v) => (
                              <article className="resource-video" key={v.id}>
                                {v.thumbnail && (
                                  <a
                                    href={v.url}
                                    target="_blank"
                                    rel="noopener noreferrer"
                                  >
                                    <img
                                      src={v.thumbnail}
                                      alt={`Thumbnail for ${v.title}`}
                                      loading="lazy"
                                      referrerPolicy="no-referrer"
                                    />
                                  </a>
                                )}
                                <div>
                                  <span className="eyebrow">YOUTUBE</span>
                                  <h4>
                                    <External href={v.url}>{v.title}</External>
                                  </h4>
                                  <p>{v.channel}</p>
                                  <small>
                                    {v.view_count === null
                                      ? "View count not supplied"
                                      : `${v.view_count.toLocaleString()} views`}
                                  </small>
                                </div>
                              </article>
                            ))}
                          </div>
                          {!result.youtube.items.length && (
                            <p className="resource-empty">
                              No video recommendations to display. The YouTube
                              search link is available without a key.
                            </p>
                          )}
                        </>
                      ) : (
                        <div className="resource-empty">
                          <Youtube size={26} />
                          <p>
                            Use Find resources to check for recommendations.
                            Without an optional API key, YouTube topic search is
                            always available.
                          </p>
                        </div>
                      )}
                    </section>
                    <section
                      className="panel discover-section"
                      aria-label="Scholarly research resources"
                    >
                      <div className="section-title">
                        <h3>
                          <BookOpen size={21} /> Research resources
                        </h3>
                        <External href={researchLink}>Search Crossref</External>
                      </div>
                      <p>
                        Scholarly metadata supplied by Crossref. Journal
                        articles, conference papers, chapters, and posted
                        content are labeled individually. Indexing does not
                        establish accuracy or peer review; full text may require
                        access.
                      </p>
                      {result ? (
                        <>
                          <Provenance section={result.research} />
                          {result.research.items.map((p) => (
                            <article className="resource-paper" key={p.doi}>
                              <div className="resource-paper-meta">
                                <span className="tag purple">
                                  {p.resource_type}
                                </span>
                                <span>
                                  {p.year} · {p.source}
                                </span>
                              </div>
                              <h4>
                                <External href={p.url}>{p.title}</External>
                              </h4>
                              <p>{p.authors.join(", ")}</p>
                              <small>DOI: {p.doi}</small>
                              {p.abstract ? (
                                <details>
                                  <summary>
                                    Read publisher-supplied abstract excerpt
                                  </summary>
                                  <p>{p.abstract}</p>
                                </details>
                              ) : (
                                <small>No abstract supplied by Crossref.</small>
                              )}
                            </article>
                          ))}
                          {!result.research.items.length && (
                            <p className="resource-empty">
                              No verified research metadata to display. Search
                              Crossref directly or try another topic.
                            </p>
                          )}
                        </>
                      ) : (
                        <div className="resource-empty">
                          <FileSearch size={26} />
                          <p>
                            No lookup has run yet. Crossref’s public API needs
                            no account or key; live lookup can be disabled in
                            server configuration.
                          </p>
                        </div>
                      )}
                    </section>
                    <p className="discover-footnote">
                      These are external learning resources, not AI-generated
                      citations. No resources are bundled or fabricated for demo
                      notes. Verify sources before relying on findings.
                    </p>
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
