// @vitest-environment jsdom
import React from "react";
import { afterEach, beforeEach, it, expect, vi } from "vitest";
import { render, screen, cleanup, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import App from "./App";
import { api, post, type Doc } from "./api";
vi.mock("./api", () => ({ api: vi.fn(), post: vi.fn() }));
const docs: Doc[] = [
  {
    id: 1,
    title: "Bundled notes",
    text: "Local source",
    pages: ["Local source"],
    demo: true,
  },
];
const stats = {
  documents: 1,
  completed: 0,
  average: 0,
  weak: 0,
  topics: [],
  history: [],
  recommendations: [
    {
      topic: "Build your baseline",
      reason: "Take a quiz to discover your weak topics.",
    },
  ],
};
beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(api).mockImplementation(async <T,>(path: string): Promise<T> => {
    if (path === "/documents") return docs as T;
    if (path === "/analytics") return stats as T;
    if (path === "/settings") return { provider: "MOCK", status: "Ready" } as T;
    if (path.startsWith("/discover/topics"))
      return { document_id: 1, topics: [], notice: "" } as T;
    if (path.endsWith("/quiz-topics") || path.endsWith("/concepts"))
      return [] as T;
    throw new Error("Unexpected request " + path);
  });
});
afterEach(cleanup);
function app(url = "/") {
  return render(
    <MemoryRouter initialEntries={[url]}>
      <App />
    </MemoryRouter>,
  );
}
it("navigates all eight pages without losing the local workspace", async () => {
  app();
  await screen.findByText("Your knowledge library");
  for (const [label, heading] of [
    ["My documents", "Your knowledge library"],
    ["Concept explorer", "Make the connections"],
    ["Practice quizzes", "A little practice goes a long way"],
    ["Progress analytics", "See how far you’ve come"],
    ["Learning roadmap", "Your personal learning roadmap"],
    ["Discover resources", "A fresh perspective on your next topic"],
    ["Settings", "Your workspace settings"],
    ["Overview", "Let’s build your next breakthrough."],
  ]) {
    await userEvent.click(screen.getByRole("link", { name: label }));
    expect(screen.getByRole("heading", { name: heading })).toBeTruthy();
  }
});
it("shows a recoverable connection error and refreshes when retry succeeds", async () => {
  const normal = vi.mocked(api).getMockImplementation()!;
  vi.mocked(api).mockRejectedValueOnce(new Error("Backend unavailable"));
  app();
  await screen.findByRole("alert");
  await userEvent.click(
    screen.getByRole("button", { name: "Retry connection" }),
  );
  await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
  expect(api).toHaveBeenCalledWith("/analytics");
});
it("uploads a local PDF and reports successful extraction", async () => {
  app("/documents");
  await screen.findByText("Bundled notes");
  const normal = vi.mocked(api).getMockImplementation()!;
  vi.mocked(api).mockImplementation(
    async <T,>(path: string, init?: RequestInit): Promise<T> =>
      init?.method === "POST"
        ? ({ id: 2, title: "physics.pdf" } as T)
        : ((await normal(path)) as T),
  );
  const file = new File(["%PDF-1.7 fixture"], "physics.pdf", {
    type: "application/pdf",
  });
  await userEvent.upload(screen.getAllByLabelText("Upload PDF notes")[0], file);
  await screen.findByText(/Uploaded physics.pdf/);
  const call = vi
    .mocked(api)
    .mock.calls.find(([, init]) => init?.method === "POST");
  expect(call?.[0]).toBe("/documents");
  expect((call?.[1]?.body as FormData).get("file")).toBe(file);
});
it("shows upload validation errors without offering a misleading connection retry", async () => {
  app("/documents");
  await screen.findByText("Bundled notes");
  vi.mocked(api).mockRejectedValueOnce(
    new Error("No usable text found. Scanned PDFs need OCR."),
  );
  await userEvent.upload(
    screen.getAllByLabelText("Upload PDF notes")[0],
    new File(["blank"], "scan.pdf", { type: "application/pdf" }),
  );
  await screen.findByRole("alert");
  expect(screen.queryByRole("button", { name: "Retry connection" })).toBeNull();
  expect(screen.getByText(/Scanned PDFs need OCR/)).toBeTruthy();
});
it("handles unknown routes without a blank screen", async () => {
  app("/missing");
  expect(
    await screen.findByRole("heading", { name: "Page not found" }),
  ).toBeTruthy();
});
