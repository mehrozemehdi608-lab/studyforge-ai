// @vitest-environment jsdom
import React from "react";
import { afterEach, beforeEach, it, expect, vi } from "vitest";
import { render, screen, cleanup, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { Concepts, QuizPage, ProviderContext } from "./App";
import { api, post } from "./api";
vi.mock("./api", () => ({ api: vi.fn(), post: vi.fn() }));
const docs = [
  {
    id: 2,
    title: "Uploaded notes",
    pages: ["source"],
    text: "source",
    demo: false,
  },
];
beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(api).mockRejectedValue(
    new Error("PreparationRequired: prepare selected notes"),
  );
});
afterEach(cleanup);
function page(quiz = false) {
  return render(
    <MemoryRouter initialEntries={["/concepts?document=2"]}>
      <ProviderContext.Provider value="NEBIUS">
        {quiz ? (
          <QuizPage docs={docs} onComplete={vi.fn()} />
        ) : (
          <Concepts docs={docs} />
        )}
      </ProviderContext.Provider>
    </MemoryRouter>,
  );
}
it("runs inference only after explicit preparation and reloads cached results", async () => {
  page();
  await screen.findByRole("alert");
  expect(post).not.toHaveBeenCalled();
  vi.mocked(post).mockImplementation(async () => {
    vi.mocked(api).mockResolvedValue([]);
    return { concepts: 0, questions: 0 } as never;
  });
  expect(screen.getByText(/sends this document's extracted text/)).toBeTruthy();
  await userEvent.click(
    screen.getByRole("button", { name: "Prepare AI study material" }),
  );
  await waitFor(() =>
    expect(post).toHaveBeenCalledWith("/documents/2/ai/prepare", {}),
  );
  await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
});
it("shows missing configuration without falling back to mock questions", async () => {
  vi.mocked(api).mockRejectedValue(
    new Error("NotConfigured: set NEBIUS_MODEL"),
  );
  page(true);
  await screen.findByRole("alert");
  expect(screen.getByRole("alert").textContent).toContain("NotConfigured");
  expect(
    (
      screen.getByRole("button", {
        name: "Start practice",
      }) as HTMLButtonElement
    ).disabled,
  ).toBe(true);
  expect(post).not.toHaveBeenCalled();
});
it("keeps preparation errors visible and allows a deliberate retry", async () => {
  vi.mocked(post).mockRejectedValue(new Error("NEBIUS rate limit reached"));
  page();
  await screen.findByRole("alert");
  await userEvent.click(
    screen.getByRole("button", { name: "Prepare AI study material" }),
  );
  await screen.findByText(/NEBIUS rate limit reached/);
  expect(
    (
      screen.getByRole("button", {
        name: "Prepare AI study material",
      }) as HTMLButtonElement
    ).disabled,
  ).toBe(false);
  expect(post).toHaveBeenCalledTimes(1);
});
