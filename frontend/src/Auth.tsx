import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useRef,
  useState,
  type ReactNode,
} from "react";
import { GraduationCap, LogOut, ShieldCheck } from "lucide-react";
import { useLocation, useNavigate } from "react-router-dom";
import { api, post, setCsrfToken } from "./api";

export type User = {
  id: string;
  display_name: string;
  email: string;
  picture_url: string | null;
};
type Session = {
  mode: "disabled" | "google";
  configured: boolean;
  user: User | null;
  csrf_token?: string | null;
};
type AuthValue = { user: User | null; signOut: () => Promise<void> };
export const AuthContext = createContext<AuthValue>({
  user: null,
  signOut: async () => {},
});
export const useAuth = () => useContext(AuthContext);

export function Avatar({
  user,
  small = false,
}: {
  user: User;
  small?: boolean;
}) {
  const [failed, setFailed] = useState(false);
  useEffect(() => setFailed(false), [user.picture_url]);
  const initials =
    user.display_name
      .trim()
      .split(/\s+/)
      .slice(0, 2)
      .map((x) => x[0])
      .join("")
      .toUpperCase() || "?";
  return (
    <span className={`avatar account-avatar${small ? " small" : ""}`}>
      {user.picture_url && !failed ? (
        <img
          src={user.picture_url}
          alt={`${user.display_name} profile`}
          referrerPolicy="no-referrer"
          onError={() => setFailed(true)}
        />
      ) : (
        <span aria-label={`${user.display_name} initials`}>{initials}</span>
      )}
    </span>
  );
}

export function AccountProfile() {
  const { user, signOut } = useAuth();
  const [busy, setBusy] = useState(false),
    [error, setError] = useState("");
  if (!user) return null;
  async function logout() {
    setBusy(true);
    setError("");
    try {
      await signOut();
    } catch {
      setError("Could not sign out. Please try again.");
    } finally {
      setBusy(false);
    }
  }
  return (
    <section className="account-profile" aria-label="Your account">
      <div className="profile">
        <Avatar user={user} />
        <div className="account-name" title={user.email}>
          {user.display_name}
          <small>{user.email}</small>
        </div>
      </div>
      <button
        className="account-signout"
        disabled={busy}
        onClick={() => void logout()}
      >
        <LogOut size={15} />
        {busy ? "Signing out…" : "Sign out"}
      </button>
      {error && (
        <p className="account-error" role="alert">
          {error}
        </p>
      )}
    </section>
  );
}

export default function AuthGate({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null),
    [error, setError] = useState("");
  const navigate = useNavigate(),
    location = useLocation();
  const generation = useRef(0);
  const authMode = useRef<Session["mode"] | null>(null);
  const load = useCallback(async () => {
    const requestGeneration = ++generation.current;
    setError("");
    try {
      const result = await api<Session>("/auth/session");
      if (requestGeneration !== generation.current) return;
      // A malformed bootstrap response must never reveal the workspace.
      if (
        !["google", "disabled"].includes(result.mode) ||
        typeof result.configured !== "boolean" ||
        (result.user &&
          (!result.user.id || !result.user.display_name || !result.csrf_token))
      )
        throw new Error();
      setCsrfToken(result.csrf_token || null);
      authMode.current = result.mode;
      setSession(result);
    } catch {
      if (requestGeneration !== generation.current) return;
      setCsrfToken(null);
      setSession(null);
      setError("Could not check your session. Please try again.");
    }
  }, []);
  useEffect(() => {
    void load();
    return () => {
      generation.current++;
      setCsrfToken(null);
    };
  }, [load]);
  useEffect(() => {
    // Refresh after returning from another tab (including sign-out/account changes).
    // Subscribe on mount, before the first profile can appear. Read the latest
    // verified mode rather than waiting for a second effect after bootstrap.
    const focus = () => {
      if (authMode.current === "google") void load();
    };
    const visible = () => {
      if (
        authMode.current === "google" &&
        document.visibilityState === "visible"
      )
        void load();
    };
    window.addEventListener("focus", focus);
    document.addEventListener("visibilitychange", visible);
    return () => {
      window.removeEventListener("focus", focus);
      document.removeEventListener("visibilitychange", visible);
    };
  }, [load]);
  useEffect(() => {
    const expired = () => {
      generation.current++;
      setSession((current) => (current ? { ...current, user: null } : current));
    };
    window.addEventListener("studyforge:session-expired", expired);
    return () =>
      window.removeEventListener("studyforge:session-expired", expired);
  }, []);
  useEffect(() => {
    if (
      session?.mode === "google" &&
      !session.user &&
      location.pathname !== "/login"
    )
      navigate("/login", { replace: true });
    else if (session?.user && location.pathname === "/login")
      navigate("/", { replace: true });
  }, [session, location.pathname, navigate]);
  async function signOut() {
    await post("/auth/logout", {});
    generation.current++;
    setCsrfToken(null);
    setSession((current) =>
      current ? { ...current, user: null, csrf_token: null } : current,
    );
  }
  if (session && (session.mode === "disabled" || session.user))
    return (
      <AuthContext.Provider
        key={session.user?.id || "local"}
        value={{ user: session.user, signOut }}
      >
        {children}
      </AuthContext.Provider>
    );
  return (
    <main className="login-screen">
      <section className="login-card" aria-labelledby="login-title">
        <div className="login-brand">
          <GraduationCap size={28} />
          <span>
            StudyForge <b>AI</b>
          </span>
        </div>
        <span className="eyebrow">YOUR LEARNING, CONNECTED</span>
        <h1 id="login-title">Welcome to StudyForge AI</h1>
        <p className="login-subtitle">
          Your personalized AI-powered learning workspace.
        </p>
        {!session && !error ? (
          <p role="status">Checking your session…</p>
        ) : (
          <>
            {(error || new URLSearchParams(location.search).has("error")) && (
              <p className="error" role="alert">
                {error ||
                  "Google sign-in could not be completed. Please try again."}
              </p>
            )}
            {error ? (
              <button className="button primary" onClick={() => void load()}>
                Try again
              </button>
            ) : session?.configured ? (
              <a
                className="button primary google-login"
                href="/api/auth/google/start"
              >
                <span className="google-letter" aria-hidden="true">
                  G
                </span>
                Continue with Google
              </a>
            ) : (
              <>
                <button className="button primary google-login" disabled>
                  Continue with Google
                </button>
                <p className="login-notice" role="status">
                  Google sign-in is not available yet. Please contact the
                  project owner.
                </p>
              </>
            )}
          </>
        )}
        <p className="login-privacy">
          <ShieldCheck size={16} />
          Sign in to keep your notes and learning progress in your own
          workspace.
        </p>
        <p className="login-footnote">
          Only your basic Google profile is requested. StudyForge never asks for
          your Google password.
        </p>
      </section>
    </main>
  );
}
