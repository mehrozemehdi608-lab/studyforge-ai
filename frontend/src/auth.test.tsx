// @vitest-environment jsdom
import React from "react";
import { afterEach, expect, it, vi } from "vitest";
import {
  render,
  screen,
  cleanup,
  fireEvent,
  waitFor,
  within,
} from "@testing-library/react";
import { MemoryRouter } from "react-router-dom";
import AuthGate, { AccountProfile, Avatar, type User } from "./Auth";
import { api, post, setCsrfToken } from "./api";
import App from "./App";

const user: User = {
  id: "user-one",
  display_name: "Ada Learner",
  email: "ada@example.test",
  picture_url: "https://lh3.googleusercontent.com/profile",
};
afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  setCsrfToken(null);
});
function mount() {
  return render(
    <MemoryRouter initialEntries={["/documents"]}>
      <AuthGate>
        <AccountProfile />
        <p>Protected learning workspace</p>
      </AuthGate>
    </MemoryRouter>,
  );
}
function response(body: unknown, status = 200) {
  return { ok: status === 200, status, json: async () => body };
}
function mockSession(session: unknown) {
  vi.stubGlobal("fetch", vi.fn().mockResolvedValue(response(session)));
}

it("shows a real Google authorization link and guards the workspace", async () => {
  mockSession({ mode: "google", configured: true, user: null });
  mount();
  expect(
    await screen.findByRole("heading", { name: "Welcome to StudyForge AI" }),
  ).toBeTruthy();
  const button = await screen.findByRole("link", {
    name: "Continue with Google",
  });
  expect(button.getAttribute("href")).toBe("/api/auth/google/start");
  expect(screen.queryByText("Protected learning workspace")).toBeNull();
  expect(
    screen.getByText("Your personalized AI-powered learning workspace."),
  ).toBeTruthy();
});

it("keeps the old application available while authentication is disabled", async () => {
  mockSession({ mode: "disabled", configured: false, user: null });
  mount();
  expect(await screen.findByText("Protected learning workspace")).toBeTruthy();
  expect(
    screen.queryByRole("link", { name: "Continue with Google" }),
  ).toBeNull();
});

it("fails closed when Google configuration is missing", async () => {
  mockSession({ mode: "google", configured: false, user: null });
  mount();
  const button = await screen.findByRole("button", {
    name: "Continue with Google",
  });
  expect((button as HTMLButtonElement).disabled).toBe(true);
  expect(screen.queryByText("Protected learning workspace")).toBeNull();
  expect(screen.getByText(/Google sign-in is not available/)).toBeTruthy();
});

it("shows loading, retry and malformed-response protection", async () => {
  const fetch = vi.fn().mockRejectedValue(new Error("offline"));
  vi.stubGlobal("fetch", fetch);
  mount();
  expect(screen.getByRole("status").textContent).toContain("Checking");
  expect(await screen.findByRole("alert")).toBeTruthy();
  fetch.mockResolvedValue(response({ mode: "unexpected" }));
  fireEvent.click(screen.getByRole("button", { name: "Try again" }));
  await waitFor(() => expect(fetch).toHaveBeenCalledTimes(2));
  expect(screen.queryByText("Protected learning workspace")).toBeNull();
});

it("restores the server profile, signs out and clears private UI", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(
      response({
        mode: "google",
        configured: true,
        user,
        csrf_token: "csrf-test",
      }),
    )
    .mockResolvedValueOnce(response({ signed_out: true }));
  vi.stubGlobal("fetch", fetch);
  mount();
  expect(await screen.findByText("Ada Learner")).toBeTruthy();
  expect(screen.getByText("ada@example.test")).toBeTruthy();
  fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
  await screen.findByRole("link", { name: "Continue with Google" });
  expect(screen.queryByText("Protected learning workspace")).toBeNull();
  const [path, init] = fetch.mock.calls[1];
  expect(path).toBe("/api/auth/logout");
  expect(init.headers.get("X-CSRF-Token")).toBe("csrf-test");
  expect(init.credentials).toBe("same-origin");
});

it("replaces a failed or absent Google image with neutral initials", () => {
  const { rerender } = render(<Avatar user={user} />);
  fireEvent.error(screen.getByRole("img", { name: "Ada Learner profile" }));
  expect(screen.getByLabelText("Ada Learner initials").textContent).toBe("AL");
  rerender(
    <Avatar
      user={{ ...user, display_name: "Grace Hopper", picture_url: null }}
    />,
  );
  expect(screen.getByLabelText("Grace Hopper initials").textContent).toBe("GH");
  expect(screen.queryByRole("img")).toBeNull();
});

it("clears protected UI when the server rejects an expired session", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(
      response({
        mode: "google",
        configured: true,
        user,
        csrf_token: "csrf-test",
      }),
    )
    .mockResolvedValueOnce(response({ detail: "Please sign in" }, 401));
  vi.stubGlobal("fetch", fetch);
  mount();
  await screen.findByText("Protected learning workspace");
  await expect(api("/documents")).rejects.toThrow("Please sign in");
  await screen.findByRole("link", { name: "Continue with Google" });
  expect(screen.queryByText("Protected learning workspace")).toBeNull();
});

it("adds CSRF to JSON and multipart changes without setting a multipart boundary", async () => {
  const fetch = vi.fn().mockResolvedValue(response({}));
  vi.stubGlobal("fetch", fetch);
  setCsrfToken("bound-to-session");
  await post("/quizzes", { document_id: 1 });
  expect(fetch.mock.calls[0][1].headers.get("Content-Type")).toBe(
    "application/json",
  );
  await api("/documents", { method: "POST", body: new FormData() });
  expect(fetch.mock.calls[1][1].headers.get("X-CSRF-Token")).toBe(
    "bound-to-session",
  );
  expect(fetch.mock.calls[1][1].headers.has("Content-Type")).toBe(false);
});

it("rechecks account state after another browser tab signs out", async () => {
  const fetch = vi
    .fn()
    .mockResolvedValueOnce(
      response({
        mode: "google",
        configured: true,
        user,
        csrf_token: "csrf-test",
      }),
    )
    .mockResolvedValueOnce(
      response({ mode: "google", configured: true, user: null }),
    );
  vi.stubGlobal("fetch", fetch);
  mount();
  await screen.findByText("Protected learning workspace");
  fireEvent(window, new Event("focus"));
  await screen.findByRole("link", { name: "Continue with Google" });
  expect(screen.queryByText("Protected learning workspace")).toBeNull();
});

it("shows the authenticated profile in the real workspace without visitor placeholders", async () => {
  vi.stubGlobal(
    "fetch",
    vi.fn().mockImplementation(async (path: string) => {
      if (path === "/api/auth/session")
        return response({
          mode: "google",
          configured: true,
          user,
          csrf_token: "csrf-test",
        });
      if (path === "/api/settings")
        return response({
          provider: "MOCK",
          status: "Ready",
          public_demo: true,
        });
      if (path === "/api/documents")
        return response([
          {
            id: 1,
            title: "Sample notes",
            text: "Source",
            pages: ["Source"],
            demo: true,
          },
        ]);
      if (path === "/api/analytics")
        return response({
          documents: 1,
          completed: 0,
          average: 0,
          weak: 0,
          topics: [],
          history: [],
          recommendations: [],
        });
      throw new Error("Unexpected request");
    }),
  );
  render(
    <MemoryRouter>
      <AuthGate>
        <App />
      </AuthGate>
    </MemoryRouter>,
  );
  await screen.findByText("Ada Learner");
  const card = await screen.findByRole("region", {
    name: "Your learning workspace",
  });
  expect(
    within(card).getByRole("heading", { name: "Your Learning Workspace" }),
  ).toBeTruthy();
  expect(card.textContent).toContain(
    "Welcome to your personalized learning space. Upload your notes, explore concepts, practice quizzes, and track your progress.",
  );
  expect(card.textContent).not.toMatch(
    /MOCK|NVIDIA|Nebius|4 MB|100,000|quiz records/,
  );
  const header = screen.getByRole("banner");
  expect(
    within(header).getByRole("img", { name: "Ada Learner profile" }),
  ).toBeTruthy();
  expect(
    within(header).getByRole("button", { name: "Guided tour" }),
  ).toBeTruthy();
  expect(header.textContent).not.toMatch(/PROVIDER/);
  expect(screen.getByRole("button", { name: "Sign out" })).toBeTruthy();
  expect(screen.queryByText("Temporary visitor workspace")).toBeNull();
  expect(screen.queryByText("Temporary visitor progress")).toBeNull();
  expect(screen.queryByText("Student workspace")).toBeNull();
});

it("does not restore a stale session response after sign-out", async () => {
  const active = response({
    mode: "google",
    configured: true,
    user,
    csrf_token: "csrf-test",
  });
  let finishRefresh!: (value: unknown) => void;
  const pending = new Promise((resolve) => {
    finishRefresh = resolve;
  });
  vi.stubGlobal(
    "fetch",
    vi
      .fn()
      .mockResolvedValueOnce(active)
      .mockReturnValueOnce(pending)
      .mockResolvedValueOnce(response({ signed_out: true })),
  );
  mount();
  await screen.findByText("Protected learning workspace");
  fireEvent(window, new Event("focus"));
  fireEvent.click(screen.getByRole("button", { name: "Sign out" }));
  await screen.findByRole("link", { name: "Continue with Google" });
  finishRefresh(active);
  await waitFor(() =>
    expect(screen.queryByText("Protected learning workspace")).toBeNull(),
  );
});
