import React, {
  useEffect,
  useState,
  createContext,
  useContext,
  useRef,
  useCallback,
} from "react";
import Discover from "./Discover";
import AdvancedQuiz from "./AdvancedQuiz";
import Tour from "./Tour";
import { AccountProfile, Avatar, useAuth } from "./Auth";
import Source from "./Source";
import { DemoContext, readPreference, savePreference } from "./demo";
import {
  NavLink,
  Routes,
  Route,
  Link,
  useLocation,
  useNavigate,
} from "react-router-dom";
import {
  LayoutDashboard,
  BookOpen,
  Network,
  ClipboardList,
  ChartNoAxesCombined,
  Route as RouteIcon,
  Settings,
  GraduationCap,
  ArrowUpRight,
  ArrowRight,
  Plus,
  FileText,
  Upload,
  Check,
  ChevronRight,
  Sparkles,
  Target,
  Clock,
  ShieldCheck,
  Menu,
  X,
  Compass,
} from "lucide-react";
import {
  ResponsiveContainer,
  AreaChart,
  Area,
  CartesianGrid,
  XAxis,
  YAxis,
  Tooltip,
  BarChart,
  Bar,
} from "recharts";
import {
  api,
  post,
  type Doc,
  type Concept,
  type Quiz,
  type Result,
  type Analytics,
} from "./api";
import { canSubmit, formatScore } from "./quiz";
import { studyLink, sourceLink } from "./quiz";
const nav = [
  ["/", "Overview", LayoutDashboard],
  ["/documents", "My documents", BookOpen],
  ["/concepts", "Concept explorer", Network],
  ["/quiz", "Practice quizzes", ClipboardList],
  ["/analytics", "Progress analytics", ChartNoAxesCombined],
  ["/roadmap", "Learning roadmap", RouteIcon],
  ["/discover", "Discover resources", Compass],
  ["/settings", "Settings", Settings],
] as const;
const ProviderContext = createContext("MOCK");
function App() {
  const { user } = useAuth();
  const [docs, setDocs] = useState<Doc[]>([]),
    [stats, setStats] = useState<Analytics | null>(null),
    [error, setError] = useState(""),
    [busy, setBusy] = useState(false),
    [mobile, setMobile] = useState(false),
    [loading, setLoading] = useState(true),
    [message, setMessage] = useState(""),
    [connectionFailed, setConnectionFailed] = useState(false);
  const location = useLocation(),
    navigate = useNavigate();
  const [tour, setTour] = useState(false);
  const [welcome, setWelcome] = useState(
    () => !readPreference("studyforge.tour.seen"),
  );
  const [demo, setDemo] = useState(() =>
    readPreference("studyforge.demo", true),
  );
  const tourButton = useRef<HTMLButtonElement>(null),
    menuButton = useRef<HTMLButtonElement>(null),
    mainRef = useRef<HTMLElement>(null);
  const demoDoc = docs.find((d) => d.demo);
  const finishTour = useCallback(() => {
    setTour(false);
    setWelcome(false);
    savePreference("studyforge.tour.seen", true);
    tourButton.current?.focus();
  }, []);
  function startDemo() {
    if (providerName !== "MOCK" || !demoDoc) return;
    setWelcome(false);
    savePreference("studyforge.tour.seen", true);
    setDemo(true);
    savePreference("studyforge.demo", true, true);
    navigate(studyLink("/documents", demoDoc.id));
  }
  function startTour() {
    if (providerName === "MOCK" && demoDoc) {
      setDemo(true);
      savePreference("studyforge.demo", true, true);
    }
    setWelcome(false);
    setTour(true);
    navigate(studyLink("/documents", demoDoc?.id));
  }
  useEffect(() => {
    if (!mobile) return;
    const handle = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        setMobile(false);
        menuButton.current?.focus();
      }
      if (
        event.key === "Tab" &&
        window.matchMedia?.("(max-width: 720px)").matches
      ) {
        const links = Array.from(
          document.querySelectorAll<HTMLElement>(
            "#workspace-navigation a, #workspace-navigation button",
          ),
        );
        const first = links[0],
          last = links[links.length - 1];
        if (event.shiftKey && document.activeElement === first) {
          event.preventDefault();
          last?.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first?.focus();
        }
      }
    };
    document.addEventListener("keydown", handle);
    document.querySelector<HTMLElement>("#workspace-navigation a")?.focus();
    return () => document.removeEventListener("keydown", handle);
  }, [mobile]);
  useEffect(() => {
    if (!tour) {
      mainRef.current?.focus({ preventScroll: true });
    }
    document.documentElement.scrollTo?.({ top: 0 });
  }, [location.pathname]);
  const [providerName, setProviderName] = useState("…");
  const [publicPreview, setPublicPreview] = useState(false);
  async function refresh() {
    try {
      // Establish the server-managed cookie before parallel data requests.
      const s = await api<{ provider: string; public_demo?: boolean }>(
        "/settings",
      );
      const [d, a] = await Promise.all([
        api<Doc[]>("/documents"),
        api<Analytics>("/analytics"),
      ]);
      setDocs(d);
      setStats(a);
      setProviderName(s.provider);
      setPublicPreview(!!s.public_demo);
      if (s.provider !== "MOCK") {
        setDemo(false);
        savePreference("studyforge.demo", false, true);
      }
      setConnectionFailed(false);
      setError("");
    } catch (e) {
      setConnectionFailed(true);
      setError((e as Error).message + " — Check that the backend is running.");
    } finally {
      setLoading(false);
    }
  }
  useEffect(() => {
    void refresh();
  }, []);
  useEffect(() => {
    setMobile(false);
  }, [location.pathname]);
  async function upload(file: File) {
    setConnectionFailed(false);
    setMessage("");
    setBusy(true);
    setError("");
    try {
      if (!file.name.toLowerCase().endsWith(".pdf"))
        throw new Error("Choose a PDF file (.pdf).");
      const maxMB = publicPreview ? 4 : 10;
      if (file.size > maxMB * 1024 * 1024)
        throw new Error(`PDF exceeds the ${maxMB} MB limit.`);
      const body = new FormData();
      body.append("file", file);
      const saved = await api<Doc>("/documents", { method: "POST", body });
      await refresh();
      setMessage(
        `Uploaded ${saved.title}. Explore its concepts in My documents.`,
      );
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  const uploadLimits = publicPreview
    ? "Up to 4 MB · 20 pages · 100,000 characters"
    : "Up to 10 MB · 200 pages · 2,000,000 characters";
  const uploader = (
    <div className="upload-control">
      <label className={"button primary " + (busy ? "disabled" : "")}>
        <Plus size={17} />
        {busy
          ? "Extracting…"
          : publicPreview
            ? "Upload demo PDF"
            : busy
              ? "Extracting…"
              : "Upload notes"}
        <input
          aria-label="Upload PDF notes"
          type="file"
          accept=".pdf,application/pdf"
          disabled={busy}
          onChange={(e) => {
            const f = e.target.files?.[0];
            if (f) void upload(f);
            e.target.value = "";
          }}
        />
      </label>
      <small className="upload-limits">{uploadLimits}</small>
    </div>
  );
  return (
    <DemoContext.Provider
      value={demo && !publicPreview && providerName === "MOCK"}
    >
      <ProviderContext.Provider value={providerName}>
        <div className={tour ? "app tour-open" : "app"}>
          <a className="skip-link" href="#main-content">
            Skip to main content
          </a>
          {mobile && (
            <button
              className="nav-backdrop"
              aria-label="Close navigation"
              onClick={() => {
                setMobile(false);
                menuButton.current?.focus();
              }}
            />
          )}
          <aside
            id="workspace-navigation"
            className={mobile ? "sidebar open" : "sidebar"}
          >
            <Link className="brand" to="/">
              <span className="logo">
                <GraduationCap />
              </span>
              StudyForge<span className="ai">AI</span>
            </Link>
            <button
              className="sidebar-close"
              aria-label="Close menu"
              onClick={() => {
                setMobile(false);
                menuButton.current?.focus();
              }}
            >
              <X size={19} />
            </button>
            <div className="workspace">YOUR WORKSPACE</div>
            <nav aria-label="Main navigation">
              {nav.map(([path, label, Icon]) => (
                <NavLink key={path} to={path} end={path === "/"}>
                  <Icon size={19} />
                  {label}
                  {path === "/" && <span className="nav-dot" />}
                </NavLink>
              ))}
            </nav>
            <div className="sidebar-note">
              <Sparkles size={20} />
              <strong>
                A little practice.
                <br />A lot of progress.
              </strong>
              <p>Turn your lecture notes into your next breakthrough.</p>
              <Link to="/quiz">
                Start a practice session <ArrowRight size={15} />
              </Link>
            </div>
            {user ? (
              <AccountProfile />
            ) : (
              <>
                <div className="local">
                  <span className="status-dot" />{" "}
                  {publicPreview
                    ? "Temporary visitor workspace"
                    : "Local workspace"}{" "}
                  <ShieldCheck size={15} />
                </div>
                <div className="profile">
                  <span className="avatar">S</span>
                  <div>
                    Student workspace
                    <small>
                      {publicPreview
                        ? "Temporary visitor progress"
                        : "Personal learning space"}
                    </small>
                  </div>
                </div>
              </>
            )}
          </aside>
          <div className="main">
            <header className="topbar">
              <button
                ref={menuButton}
                className="mobile-menu"
                aria-label="Toggle navigation"
                aria-controls="workspace-navigation"
                aria-expanded={mobile}
                onClick={() => setMobile(!mobile)}
              >
                {mobile ? <X /> : <Menu />}
              </button>
              <div className="breadcrumb">
                Workspace <ChevronRight size={14} />
                <span>
                  {location.pathname === "/source"
                    ? "Source evidence"
                    : nav.find((n) => n[0] === location.pathname)?.[1] ||
                      "Overview"}
                </span>
              </div>
              <button
                ref={tourButton}
                className="tour-launch button secondary"
                disabled={loading || connectionFailed}
                onClick={startTour}
              >
                Guided tour
              </button>
              {user ? (
                <Avatar user={user} small />
              ) : (
                <span className="avatar small">S</span>
              )}
            </header>
            <main id="main-content" ref={mainRef} tabIndex={-1}>
              {publicPreview && (
                <section
                  className="demo-banner workspace-banner"
                  aria-label="Your learning workspace"
                >
                  <div>
                    <h2>Your Learning Workspace</h2>
                    <p>
                      Welcome to your personalized learning space. Upload your
                      notes, explore concepts, practice quizzes, and track your
                      progress.
                    </p>
                  </div>
                </section>
              )}
              {demo && !publicPreview && providerName === "MOCK" && (
                <section className="demo-banner" aria-label="Demo mode">
                  <div>
                    <span className="tag purple">DEMO MODE · MOCK</span>
                    <p>
                      Credential-free presentation. External resource lookups
                      are off. NVIDIA / Nebius inference is pending and has not
                      been live-verified.
                    </p>
                  </div>
                  <div className="button-row">
                    {demoDoc && (
                      <Link
                        className="text-link"
                        to={studyLink("/documents", demoDoc.id)}
                      >
                        Sample notes
                      </Link>
                    )}
                    <button
                      className="button secondary"
                      onClick={() => {
                        if (tour) finishTour();
                        setDemo(false);
                        savePreference("studyforge.demo", false, true);
                      }}
                    >
                      Exit demo
                    </button>
                  </div>
                </section>
              )}
              {!loading && !connectionFailed && !tour && welcome && (
                <section
                  className="welcome-card"
                  aria-label="Welcome to StudyForge"
                >
                  <div>
                    <span className="eyebrow">
                      A CLEAR PATH THROUGH YOUR NOTES
                    </span>
                    <h2>Welcome to your learning workspace</h2>
                    <p>
                      Try the guided walkthrough or explore the sample notes.
                      The demo uses MOCK rules and needs no API keys.
                    </p>
                  </div>
                  <div className="button-row">
                    <button className="button primary" onClick={startTour}>
                      Take a quick tour
                    </button>
                    <button
                      className="button secondary"
                      disabled={providerName !== "MOCK" || !demoDoc}
                      onClick={startDemo}
                    >
                      Start demo
                    </button>
                    <button
                      className="text-link"
                      onClick={() => {
                        setWelcome(false);
                        savePreference("studyforge.tour.seen", true);
                      }}
                    >
                      Skip Tour
                    </button>
                  </div>
                </section>
              )}
              {!loading &&
                !welcome &&
                !tour &&
                !demo &&
                providerName === "MOCK" &&
                demoDoc && (
                  <div className="demo-entry">
                    <button className="text-link" onClick={startDemo}>
                      Start credential-free demo <ArrowRight size={15} />
                    </button>
                  </div>
                )}
              {loading && (
                <div className="notice" role="status">
                  Loading your local workspace…
                </div>
              )}
              {message && (
                <div className="success" role="status">
                  {message}
                  <button
                    aria-label="Dismiss notification"
                    onClick={() => setMessage("")}
                  >
                    <X size={16} />
                  </button>
                </div>
              )}
              {error && (
                <div className="error" role="alert">
                  {error}
                  {connectionFailed && (
                    <button
                      className="text-link"
                      onClick={() => void refresh()}
                    >
                      Retry connection
                    </button>
                  )}
                  <button
                    onClick={() => setError("")}
                    aria-label="Dismiss error"
                  >
                    <X size={16} />
                  </button>
                </div>
              )}
              <div aria-busy={loading}>
                {!loading && (
                  <Routes>
                    <Route
                      path="/"
                      element={
                        <>
                          <div className="page-heading">
                            <div>
                              <div className="eyebrow">
                                YOUR LEARNING, IN FOCUS
                              </div>
                              <h1>Let’s build your next breakthrough.</h1>
                              <p>
                                Your notes. A clearer path. One concept at a
                                time.
                              </p>
                            </div>
                            {uploader}
                          </div>
                          <section className="hero">
                            <div>
                              <span className="pill">
                                <Sparkles size={13} /> LEARN WITH DIRECTION
                              </span>
                              <h2>
                                Less guesswork.
                                <br />
                                <span>More understanding.</span>
                              </h2>
                              <p>
                                Explore your notes, put your knowledge to the
                                test,
                                <br className="desktop" /> and discover exactly
                                what to study next.
                              </p>
                              <Link className="button white" to="/quiz">
                                Start practicing <ArrowRight size={16} />
                              </Link>
                              <Link className="hero-link" to="/concepts">
                                Explore concepts <ArrowUpRight size={15} />
                              </Link>
                            </div>
                            <div className="orbit-art" aria-hidden="true">
                              <div className="orbit one" />
                              <div className="orbit two" />
                              <div className="orbit three" />
                              <div className="art-core">
                                <GraduationCap size={60} />
                              </div>
                              <div className="floating card-a">
                                <Check size={16} />
                                <span>
                                  Understand.<small>Connect the concepts</small>
                                </span>
                              </div>
                              <div className="floating card-b">
                                <Target size={18} />
                                <span>
                                  Practice.<small>Find your focus</small>
                                </span>
                              </div>
                              <span className="star s1">✦</span>
                              <span className="star s2">✦</span>
                            </div>
                          </section>
                          <div className="stats-grid">
                            {[
                              [
                                BookOpen,
                                "Documents",
                                stats?.documents ?? 0,
                                "Your knowledge library",
                              ],
                              [
                                ClipboardList,
                                "Quizzes completed",
                                stats?.completed ?? 0,
                                "Every attempt counts",
                              ],
                              [
                                ChartNoAxesCombined,
                                "Average score",
                                formatScore(
                                  stats?.average ?? 0,
                                  stats?.completed ?? 0,
                                ),
                                "Across completed quizzes",
                              ],
                              [
                                Target,
                                "Topics to revisit",
                                stats?.weak ?? 0,
                                "A little extra focus",
                              ],
                            ].map(([Icon, label, value, caption]) => {
                              const I = Icon as typeof BookOpen;
                              return (
                                <section className="stat" key={String(label)}>
                                  <div className="stat-label">
                                    {String(label)}
                                    <I size={18} />
                                  </div>
                                  <strong>{String(value)}</strong>
                                  <small>{String(caption)}</small>
                                </section>
                              );
                            })}
                          </div>
                          <div className="dashboard-grid">
                            <section className="panel">
                              <div className="section-heading">
                                <div>
                                  <h3>Your learning momentum</h3>
                                  <p>Small steps add up to real progress.</p>
                                </div>
                                <span className="tag">All attempts</span>
                              </div>
                              <Progress stats={stats} />
                            </section>
                            <section className="panel focus">
                              <div className="section-heading">
                                <h3>
                                  <Target size={18} /> Your next best step
                                </h3>
                                <span className="tag purple">PERSONALIZED</span>
                              </div>
                              <div className="focus-icon">
                                <Network size={28} />
                              </div>
                              <h2>
                                {stats?.recommendations[0]?.topic ||
                                  "Build your baseline"}
                              </h2>
                              <p>
                                {stats?.recommendations[0]?.reason ||
                                  "Start with the bundled demo notes and take your first quiz."}
                              </p>
                              <Link to="/roadmap" className="button secondary">
                                View learning roadmap <ArrowRight size={16} />
                              </Link>
                            </section>
                          </div>
                          <div className="dashboard-grid">
                            <section className="panel">
                              <div className="section-heading">
                                <h3>
                                  Your documents{" "}
                                  <span className="count">{docs.length}</span>
                                </h3>
                                <Link to="/documents">
                                  View library <ArrowUpRight size={15} />
                                </Link>
                              </div>
                              {docs.slice(0, 3).map((d) => (
                                <DocRow key={d.id} doc={d} />
                              ))}
                              {docs.length === 0 && (
                                <p>Your document library will appear here.</p>
                              )}
                            </section>
                            <section className="panel">
                              <div className="section-heading">
                                <h3>Recent activity</h3>
                                <Clock size={17} />
                              </div>
                              {stats?.history.length ? (
                                stats.history
                                  .slice(-3)
                                  .reverse()
                                  .map((h) => (
                                    <div className="activity" key={h.id}>
                                      <span className="activity-icon">
                                        <Check size={16} />
                                      </span>
                                      <div>
                                        Practice quiz completed
                                        <small>
                                          {new Date(h.date).toLocaleString()} ·{" "}
                                          {h.score}% score
                                        </small>
                                      </div>
                                    </div>
                                  ))
                              ) : (
                                <div className="empty compact">
                                  <ClipboardList size={28} />
                                  <h4>A fresh start awaits</h4>
                                  <p>
                                    Complete your first quiz to see your
                                    activity.
                                  </p>
                                  <Link to="/quiz">
                                    Take your first quiz{" "}
                                    <ArrowRight size={15} />
                                  </Link>
                                </div>
                              )}
                            </section>
                          </div>
                        </>
                      }
                    />
                    <Route
                      path="/documents"
                      element={
                        <>
                          <Heading
                            title="Your knowledge library"
                            subtitle="A home for your lecture notes. Upload, explore, and start learning."
                            action={uploader}
                          />
                          <div className="upload-zone">
                            <Upload size={28} />
                            <h3>Bring your lecture notes to life</h3>
                            <p>
                              Text-based PDFs. Scanned notes need OCR before
                              upload.
                            </p>
                            {uploader}
                          </div>
                          {docs.map((d) => (
                            <DocumentView key={d.id} doc={d} />
                          ))}
                        </>
                      }
                    />
                    <Route
                      path="/concepts"
                      element={<Concepts docs={docs} stats={stats} />}
                    />
                    <Route
                      path="/source"
                      element={<Source docs={docs} stats={stats} />}
                    />
                    <Route
                      path="/discover"
                      element={<Discover docs={docs} />}
                    />
                    <Route
                      path="/quiz"
                      element={<QuizPage docs={docs} onComplete={refresh} />}
                    />
                    <Route
                      path="/analytics"
                      element={
                        <>
                          <Heading
                            title="See how far you’ve come"
                            subtitle="Real results from your practice. A clearer picture of your understanding."
                          />
                          <section className="panel">
                            <h3>Quiz score over time</h3>
                            <Progress stats={stats} />
                          </section>
                          <div className="dashboard-grid">
                            <section className="panel">
                              <h3>Topic performance</h3>
                              {stats?.topics.length ? (
                                <div
                                  className="chart"
                                  style={{
                                    height: Math.max(
                                      240,
                                      stats.topics.length * 48,
                                    ),
                                  }}
                                >
                                  <ResponsiveContainer
                                    width="100%"
                                    height="100%"
                                  >
                                    <BarChart
                                      data={stats.topics.map((t) => ({
                                        ...t,
                                        label: `${t.topic} · ${t.document_title}`,
                                      }))}
                                      layout="vertical"
                                      margin={{ left: 30, right: 20 }}
                                    >
                                      <XAxis
                                        type="number"
                                        domain={[0, 100]}
                                        tick={{ fill: "#969bb4" }}
                                      />
                                      <YAxis
                                        dataKey="label"
                                        type="category"
                                        width={150}
                                        tick={{ fill: "#b3b7cd", fontSize: 11 }}
                                      />
                                      <Tooltip
                                        contentStyle={{
                                          background: "#202338",
                                          border: "1px solid #393d55",
                                        }}
                                      />
                                      <Bar
                                        isAnimationActive={false}
                                        dataKey="accuracy"
                                        fill="#9382ff"
                                        radius={[0, 5, 5, 0]}
                                      />
                                    </BarChart>
                                  </ResponsiveContainer>
                                </div>
                              ) : (
                                <p>
                                  No topic performance yet. Complete a quiz to
                                  get started.
                                </p>
                              )}
                              {stats?.topics.map((t) => (
                                <div
                                  className="topic-performance"
                                  key={`${t.document_id}-${t.topic}`}
                                >
                                  <div>
                                    <strong>{t.topic}</strong>
                                    <small>
                                      {t.document_title} · {t.correct}/{t.total}{" "}
                                      correct
                                    </small>
                                  </div>
                                  <div>
                                    <strong>{t.accuracy.toFixed(1)}%</strong>
                                    <small>
                                      Recent: {t.recent_accuracy.toFixed(0)}%
                                    </small>
                                  </div>
                                </div>
                              ))}
                            </section>
                            <section className="panel">
                              <h3>Quiz history</h3>
                              {stats?.history.map((h) => (
                                <div className="history-row" key={h.id}>
                                  <div>
                                    <Link
                                      className="text-link"
                                      to={`/quiz?document=${h.document_id}&review=${h.id}${h.schema_version === 2 ? "&engine=advanced" : ""}`}
                                    >
                                      Review quiz #{h.id}{" "}
                                      <ArrowUpRight size={13} />
                                    </Link>
                                    <small>
                                      {
                                        docs.find((d) => d.id === h.document_id)
                                          ?.title
                                      }
                                    </small>
                                    <small>
                                      {new Date(h.date).toLocaleString()}
                                    </small>
                                  </div>
                                  <strong>{h.score}%</strong>
                                </div>
                              ))}
                              {!stats?.history.length && (
                                <p>Your completed quizzes will appear here.</p>
                              )}
                            </section>
                          </div>
                        </>
                      }
                    />
                    <Route
                      path="/roadmap"
                      element={
                        <>
                          <Heading
                            title="Your personal learning roadmap"
                            subtitle="Focus on what matters next, with a clear reason behind every step."
                          />
                          <div className="notice">
                            <ShieldCheck size={18} /> Transparent rules: topics
                            below 70% accuracy across their last five answers
                            come first. Scores stay separate for each document;
                            lifetime results remain visible.
                          </div>
                          {stats?.recommendations.map((r, i) => (
                            <section
                              className="panel roadmap"
                              key={`${r.document_id}-${r.topic}`}
                            >
                              <span className="step">
                                {String(i + 1).padStart(2, "0")}
                              </span>
                              <div>
                                <span className="eyebrow">
                                  {stats.weak
                                    ? "REVIEW & REINFORCE"
                                    : "YOUR NEXT STEP"}
                                </span>
                                <h3>{r.topic}</h3>
                                {r.document_title && (
                                  <small>{r.document_title}</small>
                                )}
                                <p>{r.reason}</p>
                                <Link
                                  to={studyLink(
                                    "/concepts",
                                    r.document_id,
                                    r.topic,
                                  )}
                                  className="text-link"
                                >
                                  Review source concepts{" "}
                                  <ArrowRight size={16} />
                                </Link>
                                {r.document_id && (
                                  <Link
                                    className="text-link"
                                    to={studyLink(
                                      "/discover",
                                      r.document_id,
                                      r.topic,
                                    )}
                                  >
                                    Discover Resources <Compass size={16} />
                                  </Link>
                                )}
                              </div>
                              <Link
                                to={studyLink("/quiz", r.document_id, r.topic)}
                                className="button secondary"
                              >
                                Practice <ArrowRight size={16} />
                              </Link>
                            </section>
                          ))}
                        </>
                      }
                    />
                    <Route
                      path="/settings"
                      element={<SettingsPage onReset={refresh} />}
                    />
                    <Route
                      path="*"
                      element={
                        <Heading
                          title="Page not found"
                          subtitle="Use the sidebar to return to your workspace."
                        />
                      }
                    />
                  </Routes>
                )}
              </div>
              <footer>
                StudyForge AI{" "}
                <span>
                  Built for focused learning. Powered by transparent rules.
                </span>
                <span className="footer-badge">
                  {user
                    ? "PERSONAL WORKSPACE · MOCK"
                    : publicPreview
                      ? "TEMPORARY VISITOR DEMO"
                      : providerName === "MOCK"
                        ? "LOCAL & PRIVATE"
                        : providerName === "NEBIUS"
                          ? "NEBIUS · OPT-IN INFERENCE"
                          : "LOCAL WORKSPACE"}
                </span>
              </footer>
            </main>
          </div>
          {tour && (
            <Tour
              documentId={demoDoc?.id}
              onClose={finishTour}
              publicPreview={publicPreview}
              authenticated={!!user}
            />
          )}
        </div>
      </ProviderContext.Provider>
    </DemoContext.Provider>
  );
}
function Heading({
  title,
  subtitle,
  action,
}: {
  title: string;
  subtitle: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="page-heading">
      <div>
        <div className="eyebrow">STUDYFORGE WORKSPACE</div>
        <h1>{title}</h1>
        <p>{subtitle}</p>
      </div>
      {action}
    </div>
  );
}
function DocRow({ doc }: { doc: Doc }) {
  return (
    <Link className="doc-row" to={`/concepts?document=${doc.id}`}>
      <span className="file-icon">
        <FileText size={21} />
      </span>
      <div>
        <strong>{doc.title}</strong>
        <small>
          {doc.pages.length} {doc.pages.length === 1 ? "page" : "pages"} ·{" "}
          {doc.demo ? "Curated demo notes" : "Uploaded PDF"}
        </small>
      </div>
      <span className={"tag " + (doc.demo ? "purple" : "")}>
        {doc.demo ? "DEMO" : "PDF"}
      </span>
      <ChevronRight size={16} />
    </Link>
  );
}
function DocumentView({ doc }: { doc: Doc }) {
  return (
    <section className="panel document">
      <DocRow doc={doc} />
      {doc.demo && (
        <div className="notice">
          DEMO · Read the source notes, explore their concepts, complete a
          curated quiz, then see your results in analytics and your roadmap. No
          credentials needed.
        </div>
      )}
      <div className="document-actions">
        <Link className="text-link" to={studyLink("/concepts", doc.id)}>
          Explore concepts <ArrowRight size={14} />
        </Link>
        <Link className="text-link" to={studyLink("/quiz", doc.id)}>
          Practice these notes <ArrowRight size={14} />
        </Link>
      </div>
      <details>
        <summary>View extracted text</summary>
        {doc.pages.map((p, i) => (
          <div key={i}>
            <Link className="text-link" to={sourceLink(doc.id, i + 1)}>
              Open source page {i + 1} <ArrowRight size={14} />
            </Link>
            <h4>
              Page {i + 1}
              {p.trim() ? "" : " · No extractable text on this page"}
            </h4>
            <pre>{p || "This page contains no extractable text."}</pre>
          </div>
        ))}
      </details>
    </section>
  );
}
function Progress({ stats }: { stats: Analytics | null }) {
  if (!stats?.history.length)
    return (
      <div className="empty chart">
        <ChartNoAxesCombined size={36} aria-hidden="true" />
        <h4>Your progress story starts here</h4>
        <p>Complete a quiz to reveal your actual scores.</p>
      </div>
    );
  return (
    <div className="chart">
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart
          data={stats.history.map((h, i) => ({ ...h, attempt: i + 1 }))}
          margin={{ top: 20, right: 20, bottom: 0, left: -20 }}
        >
          <defs>
            <linearGradient id="score" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#a594ff" stopOpacity={0.3} />
              <stop offset="100%" stopColor="#a594ff" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid
            vertical={false}
            stroke="#2a2e43"
            strokeDasharray="4 4"
          />
          <XAxis dataKey="attempt" tick={{ fill: "#9399b2" }} />
          <YAxis domain={[0, 100]} tick={{ fill: "#9399b2" }} />
          <Tooltip
            contentStyle={{
              background: "#202338",
              border: "1px solid #393d55",
            }}
          />
          <Area
            isAnimationActive={false}
            type="monotone"
            dataKey="score"
            stroke="#a594ff"
            strokeWidth={3}
            fill="url(#score)"
            dot={{ r: 4, fill: "#a594ff" }}
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}
function useConcepts(docs: Doc[]) {
  const providerName = useContext(ProviderContext);
  const [preparing, setPreparing] = useState(false);
  const location = useLocation(),
    navigate = useNavigate();
  const requested = Number(
    new URLSearchParams(location.search).get("document"),
  );
  const selected = requested > 0 ? requested : docs[0]?.id || 0;
  const [concepts, setConcepts] = useState<Concept[]>([]),
    [available, setAvailable] = useState<string[]>([]),
    [error, setError] = useState(""),
    [loading, setLoading] = useState(false),
    [version, setVersion] = useState(0);
  useEffect(() => {
    let live = true;
    setConcepts([]);
    setAvailable([]);
    setError("");
    setLoading(!!selected);
    if (selected)
      Promise.all([
        api<Concept[]>(`/documents/${selected}/concepts`),
        api<string[]>(`/documents/${selected}/quiz-topics`),
      ])
        .then(([c, a]) => {
          if (live) {
            setConcepts(c);
            setAvailable(a);
          }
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
  }, [selected, version]);
  return {
    providerName,
    preparing,
    prepare: async () => {
      const preparedId = selected;
      setPreparing(true);
      setError("");
      try {
        await post(`/documents/${preparedId}/ai/prepare`, {});
        setVersion((v) => v + 1);
      } catch (e) {
        setError((e as Error).message);
      } finally {
        setPreparing(false);
      }
    },
    selected,
    setId: (id: number) => navigate({ search: `?document=${id}` }),
    concepts,
    available,
    error,
    loading,
    retry: () => setVersion((v) => v + 1),
  };
}
function DocSelect({
  docs,
  id,
  onChange,
  disabled = false,
}: {
  docs: Doc[];
  id: number;
  onChange: (id: number) => void;
  disabled?: boolean;
}) {
  return (
    <label className="select-label">
      Lecture notes
      <select
        disabled={disabled}
        value={id}
        onChange={(e) => onChange(Number(e.target.value))}
      >
        {!docs.length && <option value={0}>Upload notes first</option>}
        {docs.map((d) => (
          <option key={d.id} value={d.id}>
            {d.demo ? "[DEMO] " : ""}
            {d.title}
          </option>
        ))}
      </select>
    </label>
  );
}
function Concepts({
  docs,
  stats = null,
}: {
  docs: Doc[];
  stats?: Analytics | null;
}) {
  const {
    selected,
    setId,
    concepts,
    error,
    loading,
    retry,
    providerName,
    prepare,
    preparing,
  } = useConcepts(docs);
  const focusedTopic = new URLSearchParams(useLocation().search).get("topic");
  return (
    <>
      <Heading
        title="Make the connections"
        subtitle="Explore topic candidates and definitions taken directly from your notes."
      />
      <section className="panel controls">
        <DocSelect
          docs={docs}
          id={selected}
          onChange={setId}
          disabled={preparing}
        />
        <span className="tag purple">{concepts.length} TOPIC CANDIDATES</span>
      </section>
      <div className="notice">
        <ShieldCheck size={18} />{" "}
        {providerName === "MOCK"
          ? "MOCK · Deterministic extraction, not a language model."
          : "NEBIUS · Model-selected definitions validated against exact source text."}{" "}
        Definitions appear only when explicit in the text. Always check the
        source.
      </div>
      {error && (
        <p role="alert" className="error">
          {error}
          <button className="button secondary" onClick={retry}>
            Retry concepts
          </button>
        </p>
      )}
      {providerName === "NEBIUS" && !concepts.length && !!selected && (
        <PreparationButton prepare={prepare} preparing={preparing} />
      )}
      {loading && <p role="status">Reading concepts…</p>}
      <div className="concept-grid">
        {[...concepts]
          .sort(
            (a, b) =>
              Number(b.topic === focusedTopic) -
              Number(a.topic === focusedTopic),
          )
          .map((c) => (
            <section
              className={
                c.topic === focusedTopic
                  ? "panel concept focused"
                  : "panel concept"
              }
              key={c.id}
            >
              <span className="concept-icon">
                <Network size={20} />
              </span>
              <span className="tag">PAGE {c.page}</span>
              <h3>{c.topic}</h3>
              {stats?.topics
                .filter(
                  (t) =>
                    t.document_id === selected &&
                    t.topic === c.topic &&
                    t.recent_accuracy < 70,
                )
                .map((t) => (
                  <div className="weak-topic-label" key={t.topic}>
                    <Target size={14} /> Review next ·{" "}
                    {t.recent_accuracy.toFixed(0)}% across the last{" "}
                    {t.recent_total} answers
                  </div>
                ))}
              <p>
                {c.ambiguous
                  ? "Conflicting definitions found for this term; excluded from quizzes. Review the source document."
                  : c.definition ||
                    "No explicit definition found. Review the source excerpt below."}
              </p>
              <div className="excerpt">
                <span>SOURCE EXCERPT · PAGE {c.page}</span>
                <blockquote>{c.excerpt}</blockquote>
              </div>
              <div className="context-links">
                <Link
                  className="text-link"
                  to={sourceLink(selected, c.page, c.topic)}
                >
                  Source page {c.page} <FileText size={14} />
                </Link>
                {!c.ambiguous && c.definition && (
                  <Link
                    className="text-link"
                    to={studyLink("/quiz", selected, c.topic)}
                  >
                    Practice topic <ArrowRight size={14} />
                  </Link>
                )}
              </div>
              <Link
                className="button secondary"
                to={studyLink("/discover", selected, c.topic)}
              >
                <Compass size={16} /> Discover Resources
              </Link>
            </section>
          ))}
      </div>
      {!loading && !error && !concepts.length && (
        <div className="empty panel">
          <BookOpen />
          <h3>No topic candidates yet</h3>
          <p>
            Try the bundled demo, or notes with headings and explicit
            definitions such as “Term is …”.
          </p>
        </div>
      )}
    </>
  );
}
function QuizPage({
  docs,
  onComplete,
}: {
  docs: Doc[];
  onComplete: () => Promise<void>;
}) {
  const location = useLocation(),
    navigate = useNavigate();
  const query = new URLSearchParams(location.search);
  const advanced = query.get("engine") === "advanced";
  function switchEngine() {
    if (advanced) query.delete("engine");
    else query.set("engine", "advanced");
    navigate(location.pathname + "?" + query.toString());
  }
  return (
    <>
      {!query.has("review") && (
        <div className="notice quiz-engine-choice">
          <span>
            {advanced
              ? "Advanced local practice"
              : "Classic definition practice"}
          </span>
          <button className="button secondary" onClick={switchEngine}>
            {advanced ? "Use classic practice" : "Try advanced local practice"}
          </button>
        </div>
      )}
      {advanced ? (
        <AdvancedQuiz docs={docs} onComplete={onComplete} />
      ) : (
        <LegacyQuizPage docs={docs} onComplete={onComplete} />
      )}
    </>
  );
}
function LegacyQuizPage({
  docs,
  onComplete,
}: {
  docs: Doc[];
  onComplete: () => Promise<void>;
}) {
  const {
    selected,
    setId,
    available,
    error: conceptError,
    loading,
    retry,
    providerName,
    prepare,
    preparing,
  } = useConcepts(docs);
  const location = useLocation(),
    navigate = useNavigate();
  const query = new URLSearchParams(location.search),
    topic = query.get("topic"),
    review = query.get("review");
  const [topics, setTopics] = useState<string[]>([]),
    [count, setCount] = useState(5),
    [quiz, setQuiz] = useState<Quiz | null>(null),
    [answers, setAnswers] = useState<Record<string, number>>({}),
    [result, setResult] = useState<Result | null>(null),
    [busy, setBusy] = useState(false),
    [error, setError] = useState(""),
    [reviewing, setReviewing] = useState(false);
  useEffect(() => {
    setTopics(topic ? [topic] : []);
    setError("");
  }, [selected, topic]);
  useEffect(() => {
    let live = true;
    setQuiz(null);
    setResult(null);
    setAnswers({});
    setError("");
    setReviewing(!!review);
    if (review)
      api<Quiz & { result: Result | null }>(`/quizzes/${review}`)
        .then((q) => {
          if (live) {
            setQuiz(q);
            setResult(q.result);
          }
        })
        .catch((e) => {
          if (live) setError(e.message);
        })
        .finally(() => {
          if (live) setReviewing(false);
        });
    return () => {
      live = false;
    };
  }, [review, selected]);
  const selectedDoc = docs.find(
    (d) => d.id === (quiz?.document_id || selected),
  );
  const eligible = available.filter(
    (t) => !topics.length || topics.includes(t),
  );
  async function start() {
    setBusy(true);
    setError("");
    try {
      const q = await post<Quiz>("/quizzes", {
        document_id: selected,
        topics,
        count,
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
      setResult(await post<Result>(`/quizzes/${quiz.id}/submit`, { answers }));
      await onComplete();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  function leave() {
    setQuiz(null);
    setAnswers({});
    setResult(null);
    setError("");
    if (review) navigate(studyLink("/quiz", quiz?.document_id || selected));
  }
  return (
    <>
      <Heading
        title="A little practice goes a long way"
        subtitle="Source-grounded questions. Honest feedback. A better idea of what comes next."
      />
      {(error || conceptError) && (
        <div className="error" role="alert">
          {error || conceptError}
          {conceptError && (
            <button className="button secondary" onClick={retry}>
              Retry
            </button>
          )}
        </div>
      )}
      {reviewing ? (
        <div className="notice" role="status">
          Loading saved quiz…
        </div>
      ) : !quiz ? (
        <section className="panel quiz-setup">
          <span className="pill">
            <ClipboardList size={14} /> {providerName} · SOURCE-GROUNDED
            PRACTICE
          </span>
          <h2>What will you learn today?</h2>
          <p>
            Your weaker topics come first, based on up to five recent answers
            per topic and document.
          </p>
          <DocSelect
            docs={docs}
            id={selected}
            onChange={setId}
            disabled={preparing}
          />
          {providerName === "NEBIUS" && !!conceptError && !!selected && (
            <PreparationButton prepare={prepare} preparing={preparing} />
          )}
          <label className="select-label">
            Question count
            <select
              value={count}
              onChange={(e) => setCount(Number(e.target.value))}
            >
              {[1, 3, 5, 8, 10, 20].map((n) => (
                <option key={n} value={n}>
                  {n} {n === 1 ? "question" : "questions"}
                </option>
              ))}
            </select>
          </label>
          {loading ? (
            <p role="status">Checking source-grounded questions…</p>
          ) : (
            <>
              <h4>
                Choose topics{" "}
                <span className="muted">· Leave empty for all</span>
              </h4>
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
                            : topics.filter((x) => x !== t),
                        )
                      }
                    />
                    {t}
                  </label>
                ))}
              </div>
              {!conceptError && !available.length && (
                <div className="notice" role="status">
                  Not enough structured information for a reliable quiz. Notes
                  need{" "}
                  {providerName === "NEBIUS"
                    ? "four validated"
                    : "at least two distinct, unambiguous"}{" "}
                  definitions such as “Gravity is …”. Headings and conflicting
                  definitions are excluded. Try the bundled demo or another
                  document.
                </div>
              )}
              {!!available.length && (
                <p className="availability" role="status">
                  {eligible.length} reliable{" "}
                  {eligible.length === 1 ? "question" : "questions"} available
                  {topics.length ? " for your selected topics" : ""}. This
                  session will include {Math.min(count, eligible.length)}.
                </p>
              )}
              {!!available.length && !eligible.length && (
                <p className="notice">
                  The linked topic has no reliable question. Clear the selection
                  to practice other topics.
                </p>
              )}
              {topics.length > 0 && (
                <button className="text-link" onClick={() => setTopics([])}>
                  Clear topic selection
                </button>
              )}
            </>
          )}
          <div className="notice">
            {providerName} provider ·{" "}
            {providerName === "MOCK"
              ? selectedDoc?.demo
                ? "Curated demo prompts · No language model."
                : "Deterministic definition templates · No language model."
              : "Validated extractive model questions."}{" "}
            Every answer comes from the selected notes.
          </div>
          <button
            className="button primary"
            onClick={start}
            disabled={
              busy || loading || !!conceptError || !selected || !eligible.length
            }
          >
            {busy ? "Preparing…" : "Start practice"}
            <ArrowRight size={16} />
          </button>
          {docs.some((d) => d.demo) && (
            <Link
              className="demo-link"
              to={studyLink("/quiz", docs.find((d) => d.demo)!.id)}
            >
              Use bundled demo notes <ArrowRight size={14} />
            </Link>
          )}
        </section>
      ) : result ? (
        <>
          <section className="panel results">
            <span className="eyebrow">
              {review ? "SAVED QUIZ REVIEW" : "PRACTICE COMPLETE"} ·{" "}
              {quiz.questions.some((q) => q.kind === "nebius-extractive")
                ? "NEBIUS"
                : "MOCK"}{" "}
              PROVIDER
            </span>
            <h2>{result.score}%</h2>
            <p>
              {result.details.filter((d) => d.correct).length} of{" "}
              {result.details.length} correct · {selectedDoc?.title}. Your
              progress is saved.
            </p>
            <div className="button-row">
              <button className="button primary" onClick={leave}>
                Practice again
              </button>
              <Link className="button secondary" to="/roadmap">
                View roadmap <ArrowRight size={16} />
              </Link>
            </div>
          </section>
          {result.details.map((d, i) => (
            <section key={i} className="panel answer-review">
              <span className={"tag " + (d.correct ? "green" : "amber")}>
                {d.correct ? "CORRECT" : "REVIEW THIS"}
              </span>
              <h3>{d.topic}</h3>
              <p>Your answer: {d.selected}</p>
              {!d.correct && <p>Expected: {d.expected}</p>}
              <div className="excerpt">
                <span>
                  SOURCE EXPLANATION · {selectedDoc?.title} · PAGE {d.page}
                </span>
                <blockquote>{d.explanation}</blockquote>
              </div>
              <div className="context-links">
                <Link
                  className="text-link"
                  to={sourceLink(quiz.document_id, d.page, d.topic)}
                >
                  Open source page <FileText size={14} />
                </Link>
                <Link
                  className="text-link"
                  to={studyLink("/discover", quiz.document_id, d.topic)}
                >
                  Discover Resources <Compass size={14} />
                </Link>
              </div>
              <Link
                className="text-link"
                to={studyLink("/concepts", quiz.document_id, d.topic)}
              >
                Review source concepts <ArrowRight size={14} />
              </Link>
            </section>
          ))}
        </>
      ) : (
        <>
          <div className="notice">
            {quiz.questions.some((q) => q.kind === "nebius-extractive")
              ? "NEBIUS · Validated extractive questions"
              : selectedDoc?.demo
                ? "MOCK · Curated demo"
                : "MOCK · Source-definition templates"}{" "}
            · {selectedDoc?.title}
          </div>
          <div className="quiz-progress">
            <span>
              {Object.keys(answers).length} of {quiz.questions.length} answered
            </span>
            <span>One answer per question</span>
          </div>
          {quiz.questions.map((q, i) => (
            <section className="panel question" key={q.id}>
              <span className="eyebrow">
                QUESTION {i + 1} OF {quiz.questions.length} · {q.topic}
                {q.page ? ` · SOURCE PAGE ${q.page}` : ""}
              </span>
              <h2>{q.prompt}</h2>
              <div className="options" role="radiogroup" aria-label={q.prompt}>
                {q.options.map((o, j) => (
                  <label
                    className={
                      answers[q.id] === j ? "option selected" : "option"
                    }
                    key={j}
                  >
                    <input
                      type="radio"
                      name={q.id}
                      checked={answers[q.id] === j}
                      onChange={() => setAnswers({ ...answers, [q.id]: j })}
                    />
                    <span className="option-letter">
                      {String.fromCharCode(65 + j)}
                    </span>
                    {o}
                  </label>
                ))}
              </div>
            </section>
          ))}
          <div className="button-row">
            <button
              className="button primary"
              disabled={
                busy ||
                !canSubmit(
                  quiz.questions.map((q) => q.id),
                  answers,
                )
              }
              onClick={submit}
            >
              {busy ? "Saving…" : "Submit answers"}
              <Check size={16} />
            </button>
            <button
              disabled={busy}
              className="button secondary"
              onClick={leave}
            >
              Leave quiz
            </button>
          </div>
        </>
      )}
    </>
  );
}

function SettingsPage({ onReset }: { onReset: () => Promise<void> }) {
  const { user } = useAuth();
  const [settings, setSettings] = useState<{
    public_demo?: boolean;
  } | null>(null);
  const [error, setError] = useState(""),
    [confirm, setConfirm] = useState(false),
    [resetting, setResetting] = useState(false),
    [notice, setNotice] = useState("");
  async function reset() {
    setResetting(true);
    setError("");
    try {
      const r = await post<{ reset_quizzes: number }>("/demo/reset", {
        confirm: true,
      });
      setNotice(
        `Reset ${r.reset_quizzes} demo quiz records. Uploaded documents and their progress are unchanged.`,
      );
      setConfirm(false);
      await onReset();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setResetting(false);
    }
  }
  useEffect(() => {
    api<typeof settings>("/settings")
      .then(setSettings)
      .catch(() =>
        setError(
          "Could not load workspace settings. Please refresh and try again.",
        ),
      );
  }, []);
  return (
    <>
      <Heading
        title="Your workspace settings"
        subtitle="Manage your sample practice progress."
      />
      {error && (
        <div className="error" role="alert">
          {error}
        </div>
      )}
      {!settings && !error && <p role="status">Loading settings…</p>}
      <section className="panel settings-card">
        <span className="eyebrow">DEMO WORKSPACE</span>
        <h2>Reset sample quiz progress</h2>
        {settings?.public_demo && !user && (
          <p>
            Reset affects only this visitor’s sample quizzes. Uploaded notes and
            their results remain until session expiry.
          </p>
        )}
        <p>
          Clear only quizzes linked to bundled DEMO notes. Keep all uploaded
          documents, their quiz results, and the sample notes themselves.
        </p>
        {notice && (
          <div className="success" role="status">
            {notice}
          </div>
        )}
        {confirm ? (
          <div role="group" aria-label="Confirm demo progress reset">
            <p>
              This clears sample quiz answers and results. Your uploaded notes
              and results will be preserved.
            </p>
            <div className="button-row">
              <button
                className="button secondary"
                disabled={resetting}
                onClick={() => setConfirm(false)}
              >
                Cancel
              </button>
              <button
                className="button primary"
                disabled={resetting}
                onClick={reset}
              >
                {resetting ? "Resetting…" : "Confirm reset demo progress"}
              </button>
            </div>
          </div>
        ) : (
          <button
            className="button secondary"
            disabled={resetting || !settings}
            onClick={() => setConfirm(true)}
          >
            Reset demo progress
          </button>
        )}
      </section>
      {settings && (
        <details className="settings-privacy">
          <summary>Privacy notice</summary>
          <p>
            {user
              ? "Your notes and progress are linked to your Google account and remain after sign-out or login expiry. This demonstration has bounded storage; keep your original notes. Only your basic profile is stored. Research searches share the selected topic with Crossref. Contact the project owner to request account or data deletion."
              : settings.public_demo
                ? "Your uploads and progress belong to this browser session and expire after one hour. Use nonsensitive notes. Research searches share only the selected topic with Crossref."
                : "This local workspace is intended for your own device. Research searches share only the selected topic with Crossref. Preparing notes with an external AI provider sends their text to that provider."}
          </p>
        </details>
      )}
    </>
  );
}
export default App;
function PreparationButton({
  prepare,
  preparing,
}: {
  prepare: () => Promise<void>;
  preparing: boolean;
}) {
  return (
    <div className="notice">
      <p>
        Preparation sends this document's extracted text to the configured
        NEBIUS model. Existing validated material is reused. No automatic
        inference or retries.
      </p>
      <button
        className="button primary"
        disabled={preparing}
        onClick={() => void prepare()}
      >
        {preparing
          ? "Preparing AI study material…"
          : "Prepare AI study material"}
      </button>
    </div>
  );
}
export { QuizPage, SettingsPage, Concepts, ProviderContext };
