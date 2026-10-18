// @vitest-environment jsdom
import React from "react";
import { afterEach, beforeEach, it, expect, vi } from "vitest";
import {
  render,
  screen,
  cleanup,
  waitFor,
  within,
  act,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import Discover, { type DiscoverResult } from "./Discover";
import { Concepts } from "./App";
import { api, post } from "./api";
vi.mock("./api", () => ({ api: vi.fn(), post: vi.fn() }));
const docs = [
  {
    id: 1,
    title: "Offline fixture notes",
    text: "Gravity",
    pages: ["Gravity"],
    demo: false,
  },
];
const choices = {
  document_id: 1,
  notice: "",
  topics: [
    {
      topic: "Gravity",
      reason: "0% across the last 2 answers; review this weak topic.",
      weak: true,
      recent_accuracy: 0,
    },
    {
      topic: "Velocity",
      reason: "No quiz answers yet.",
      weak: false,
      recent_accuracy: null,
    },
  ],
};
const result: DiscoverResult = {
  document_id: 1,
  topic: "Gravity",
  reason: choices.topics[0].reason,
  youtube: {
    items: [],
    status: "setup",
    notice: "YouTube recommendations need an optional YOUTUBE_API_KEY.",
    search_url: "https://www.youtube.com/results?search_query=Gravity",
    fetched_at: null,
  },
  research: {
    items: [],
    status: "live",
    notice: "No relevant complete metadata returned.",
    search_url: "https://search.crossref.org/?q=Gravity",
    fetched_at: "2026-10-17T12:00:00Z",
  },
};
beforeEach(() => {
  vi.resetAllMocks();
  vi.mocked(api).mockResolvedValue(choices);
  vi.mocked(post).mockImplementation(async (_path, body) => ({
    ...result,
    topic: (body as { topic: string }).topic,
  }));
});
afterEach(cleanup);
function page(url = "/discover?document=1", notes = docs) {
  return render(
    <MemoryRouter initialEntries={[url]}>
      <Discover docs={notes} />
    </MemoryRouter>,
  );
}
const paper = {
  title: "Offline paper fixture",
  authors: ["Fixture Author"],
  year: 2024,
  doi: "10.9999/test",
  url: "https://doi.org/10.9999/test",
  abstract: "Source abstract fixture.",
  resource_type: "Journal article",
  source: "Crossref",
};
function researchCard() {
  return screen.getByRole("region", { name: "Scholarly research resources" });
}
it("automatically searches the existing first topic and retains weak-topic guidance", async () => {
  page();
  await screen.findByText("No results found.");
  expect(screen.getByText(/0% across the last 2 answers/)).toBeTruthy();
  expect(post).toHaveBeenCalledExactlyOnceWith("/discover/search", {
    document_id: 1,
    topic: "Gravity",
  });
  expect(screen.queryByRole("button", { name: "Find resources" })).toBeNull();
  const youtube = screen.getByRole("region", {
    name: "YouTube video resources",
  });
  expect(youtube.children).toHaveLength(3);
  expect(
    within(youtube).getByText(
      "Find relevant YouTube videos to better understand Gravity.",
    ),
  ).toBeTruthy();
  expect(within(youtube).getAllByRole("link")).toHaveLength(1);
  expect(youtube.textContent).not.toMatch(
    /SETUP|API|key|metadata|recommendations|popularity/i,
  );
});
it("keeps encoded YouTube search independent of the automatic research request", async () => {
  const topic = "Binary Search Trees & C++ / café";
  vi.mocked(api).mockResolvedValue({
    ...choices,
    topics: [{ ...choices.topics[0], topic }],
  });
  page(`/discover?document=1&topic=${encodeURIComponent(topic)}`);
  await screen.findByText("No results found.");
  const link = screen.getByRole("link", { name: "Search YouTube" });
  expect(link.getAttribute("href")).toBe(
    "https://www.youtube.com/results?search_query=" +
      encodeURIComponent(topic + " lecture tutorial"),
  );
  expect(link.getAttribute("target")).toBe("_blank");
  expect(link.getAttribute("rel")).toBe("noopener noreferrer");
  link.addEventListener("click", (event) => event.preventDefault(), {
    once: true,
  });
  await userEvent.click(link);
  expect(screen.getByRole("heading", { name: topic })).toBeTruthy();
  expect(post).toHaveBeenCalledTimes(1);
});
it.each(["live", "cached"] as const)(
  "displays only returned research title links for %s results",
  async (status) => {
    vi.mocked(post).mockResolvedValue({
      ...result,
      research: { ...result.research, status, items: [paper] },
    });
    page();
    const link = await screen.findByRole("link", { name: paper.title });
    expect(link.getAttribute("href")).toBe(paper.url);
    expect(link.getAttribute("target")).toBe("_blank");
    expect(link.getAttribute("rel")).toBe("noopener noreferrer");
    expect(within(researchCard()).getAllByRole("link")).toHaveLength(1);
    expect(researchCard().textContent).not.toMatch(
      /Crossref|LIVE RETRIEVAL|CACHED RETRIEVAL|Retrieved|2026|2024|Fixture Author|abstract|metadata|indexing/i,
    );
    expect(screen.queryByRole("link", { name: "Search Crossref" })).toBeNull();
    expect(screen.queryByText("No results found.")).toBeNull();
  },
);
it("renders exactly one concise empty state for a successful empty response", async () => {
  page();
  await screen.findByText("No results found.");
  expect(within(researchCard()).getAllByText("No results found.")).toHaveLength(
    1,
  );
  expect(researchCard().textContent).toBe(
    " Research ResourcesNo results found.",
  );
  expect(within(researchCard()).queryAllByRole("link")).toHaveLength(0);
});
it("keeps loading distinct from a successful empty search", async () => {
  let finish!: (value: DiscoverResult) => void;
  vi.mocked(post).mockReturnValue(
    new Promise<DiscoverResult>((resolve) => {
      finish = resolve;
    }),
  );
  page();
  await screen.findByText("Finding articles…");
  expect(researchCard().getAttribute("aria-busy")).toBe("true");
  expect(screen.queryByText("No results found.")).toBeNull();
  finish(result);
  await screen.findByText("No results found.");
  expect(researchCard().getAttribute("aria-busy")).toBe("false");
});
it("shows a friendly network error and retries without showing technical details or empty success", async () => {
  vi.mocked(post).mockRejectedValueOnce(
    new Error("Crossref HTTP 429, internal endpoint details"),
  );
  page();
  await screen.findByText(
    "Research search is unavailable right now. Please try again.",
  );
  expect(screen.queryByText("No results found.")).toBeNull();
  expect(researchCard().textContent).not.toMatch(/HTTP|429|endpoint|Crossref/);
  await userEvent.click(
    within(researchCard()).getByRole("button", { name: "Try again" }),
  );
  await screen.findByText("No results found.");
  expect(post).toHaveBeenCalledTimes(2);
});
it.each(["unavailable", "disabled", "setup"] as const)(
  "does not mistake %s service status for zero results",
  async (status) => {
    vi.mocked(post).mockResolvedValue({
      ...result,
      research: {
        ...result.research,
        status,
        notice: "Technical provider configuration",
      },
    });
    page();
    await screen.findByText(
      "Research search is unavailable right now. Please try again.",
    );
    expect(screen.queryByText("No results found.")).toBeNull();
    expect(screen.queryByText("Technical provider configuration")).toBeNull();
  },
);
it("discards stale results when changing topic while a request is pending", async () => {
  let finishOld!: (value: DiscoverResult) => void;
  vi.mocked(post).mockImplementationOnce(
    () =>
      new Promise<DiscoverResult>((resolve) => {
        finishOld = resolve;
      }),
  );
  vi.mocked(post).mockResolvedValueOnce({
    ...result,
    topic: "Velocity",
    research: {
      ...result.research,
      items: [{ ...paper, title: "Velocity fixture" }],
    },
  });
  page();
  await screen.findByText("Finding articles…");
  await userEvent.click(screen.getByRole("button", { name: /Velocity/ }));
  await screen.findByRole("link", { name: "Velocity fixture" });
  await act(async () => {
    finishOld({ ...result, research: { ...result.research, items: [paper] } });
  });
  await waitFor(() =>
    expect(screen.queryByRole("link", { name: paper.title })).toBeNull(),
  );
  expect(screen.getByRole("link", { name: "Velocity fixture" })).toBeTruthy();
  expect(
    screen.getByText(
      "Find relevant YouTube videos to better understand Velocity.",
    ),
  ).toBeTruthy();
});
it("ignores unsafe destinations and does not invent a replacement URL", async () => {
  vi.mocked(post).mockResolvedValue({
    ...result,
    research: {
      ...result.research,
      items: [
        { ...paper, url: "javascript:alert(1)" },
        { ...paper, doi: "another", url: "https://private@example.org/paper" },
      ],
    },
  });
  page();
  await screen.findByText("No results found.");
  expect(within(researchCard()).queryAllByRole("link")).toHaveLength(0);
});
it("handles response mismatches as retrieval errors", async () => {
  vi.mocked(post).mockResolvedValue({ ...result, topic: "Another topic" });
  page();
  await screen.findByText(
    "Research search is unavailable right now. Please try again.",
  );
  expect(screen.queryByText("No results found.")).toBeNull();
});
it("does not search when documents or valid topics are absent", async () => {
  const first = page("/discover", []);
  expect(
    screen.getByRole("link", { name: "Open document library" }),
  ).toBeTruthy();
  expect(api).not.toHaveBeenCalled();
  first.unmount();
  vi.mocked(api).mockResolvedValueOnce({ ...choices, topics: [] });
  const second = page();
  await screen.findByText("No source topics available yet");
  second.unmount();
  page("/discover?document=1&topic=Unknown");
  await screen.findByText(
    "Choose a topic from this document to discover relevant resources.",
  );
  expect(post).not.toHaveBeenCalled();
  expect(screen.queryByRole("link", { name: "Search YouTube" })).toBeNull();
});
it("uses a concise topic-loading error and supports reloading without leaking service details", async () => {
  vi.mocked(api).mockRejectedValueOnce(new Error("Internal provider setup details"));
  page();
  await screen.findByText("Could not load topics. Please try again.");
  expect(screen.queryByText("Internal provider setup details")).toBeNull();
  expect(post).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Reload topics" }));
  await screen.findByText("No results found.");
});
it("links each concept to its exact document/topic in Discover", async () => {
  vi.mocked(api).mockImplementation(
    async <T,>(path: string) =>
      (path.endsWith("/concepts")
        ? [
            {
              id: "c",
              topic: "Gravity & mass",
              definition: "Exact source definition",
              page: 1,
              excerpt: "Source excerpt",
            },
          ]
        : []) as T,
  );
  render(
    <MemoryRouter initialEntries={["/concepts?document=1"]}>
      <Concepts docs={docs} />
    </MemoryRouter>,
  );
  const card = await screen.findByRole("heading", { name: "Gravity & mass" });
  const link = within(card.closest("section")!).getByRole("link", {
    name: "Discover Resources",
  });
  expect(link.getAttribute("href")).toBe(
    "/discover?document=1&topic=Gravity+%26+mass",
  );
});
