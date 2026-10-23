export type Doc = {
  id: number;
  title: string;
  text: string;
  pages: string[];
  demo: boolean;
};
export type Concept = {
  id: string;
  topic: string;
  definition: string | null;
  ambiguous?: boolean;
  excerpt: string;
  page: number;
};
export type Question = {
  kind?: string;
  page?: number | null;
  id: string;
  topic: string;
  prompt: string;
  options: string[];
};
export type Quiz = { id: number; document_id: number; questions: Question[] };
export type Result = {
  score: number;
  details: {
    topic: string;
    correct: boolean;
    selected: string;
    expected: string;
    explanation: string;
    page: number;
  }[];
};
export type Analytics = {
  documents: number;
  completed: number;
  average: number;
  weak: number;
  topics: {
    document_id: number;
    document_title: string;
    recent_accuracy: number;
    recent_total: number;
    topic: string;
    correct: number;
    total: number;
    accuracy: number;
  }[];
  history: {
    id: number;
    score: number;
    date: string;
    document_id: number;
    schema_version?: number;
  }[];
  recommendations: {
    document_id?: number | null;
    document_title?: string;
    topic: string;
    reason: string;
  }[];
};
let csrfToken: string | null = null;
export function setCsrfToken(value: string | null) {
  csrfToken = value;
}
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  let options = init;
  if (
    csrfToken &&
    !["GET", "HEAD"].includes(init?.method?.toUpperCase() || "GET")
  ) {
    const headers = new Headers(init?.headers);
    headers.set("X-CSRF-Token", csrfToken);
    options = { ...init, headers, credentials: "same-origin" };
  }
  const response = await fetch("/api" + path, options);
  if (response.status === 401 && csrfToken) {
    setCsrfToken(null);
    window.dispatchEvent(new Event("studyforge:session-expired"));
  }
  if (!response.ok) {
    let message = "Request failed";
    try {
      const body = await response.json();
      message =
        typeof body.detail === "string"
          ? body.detail
          : "Please check your input and try again.";
    } catch {}
    throw new Error(message);
  }
  return response.json();
}
export const post = <T>(path: string, body: unknown) =>
  api<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
