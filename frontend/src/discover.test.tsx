// @vitest-environment jsdom
import React from "react";
import { afterEach, beforeEach, it, expect, vi } from "vitest";
import {
  render,
  screen,
  cleanup,
  waitFor,
  within,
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
  vi.mocked(post).mockResolvedValue(result);
});
afterEach(cleanup);
function page(url = "/discover?document=1", notes = docs) {
  return render(
    <MemoryRouter initialEntries={[url]}>
      <Discover docs={notes} />
    </MemoryRouter>,
  );
}
it("shows weak-topic reasons and useful external searches without automatic requests", async () => {
  page();
  await screen.findByRole("heading", { name: "Gravity" });
  expect(screen.getByText(/0% across the last 2 answers/)).toBeTruthy();
  expect(post).not.toHaveBeenCalled();
  const link = screen.getByRole("link", { name: "Search YouTube" });
  expect(link.getAttribute("href")).toContain("Gravity%20lecture%20tutorial");
  expect(link.getAttribute("target")).toBe("_blank");
  expect(link.getAttribute("rel")).toContain("noopener");
});
it("searches explicitly and shows honest no-key and empty results", async () => {
  page();
  await screen.findByRole("button", { name: "Find resources" });
  await userEvent.click(screen.getByRole("button", { name: "Find resources" }));
  await screen.findByText(/recommendations need an optional YOUTUBE_API_KEY/);
  expect(post).toHaveBeenCalledWith("/discover/search", {
    document_id: 1,
    topic: "Gravity",
  });
  expect(screen.getByText(/No verified research metadata/)).toBeTruthy();
  expect(screen.getByText("LIVE RETRIEVAL")).toBeTruthy();
});
it("renders returned video metadata, scholarly types, abstracts, and cache provenance", async () => {
  vi.mocked(post).mockResolvedValue({
    ...result,
    youtube: {
      ...result.youtube,
      status: "cached",
      fetched_at: "2026-10-17T12:00:00Z",
      items: [
        {
          id: "aaaaaaaaaaa",
          title: "Offline gravity video fixture",
          channel: "Fixture channel",
          thumbnail: "https://i.ytimg.com/vi/aaaaaaaaaaa/mqdefault.jpg",
          view_count: 1200,
          url: "https://www.youtube.com/watch?v=aaaaaaaaaaa",
        },
      ],
    },
    research: {
      ...result.research,
      items: [
        {
          title: "Offline paper fixture",
          authors: ["Fixture Author"],
          year: 2024,
          doi: "10.9999/test",
          url: "https://doi.org/10.9999/test",
          abstract: "Source abstract fixture.",
          resource_type: "Preprint / posted content",
          source: "Crossref",
        },
      ],
    },
  });
  page();
  await screen.findByRole("button", { name: "Find resources" });
  await userEvent.click(screen.getByRole("button", { name: "Find resources" }));
  await screen.findByText("CACHED RETRIEVAL");
  expect(screen.getByText("Fixture channel")).toBeTruthy();
  expect(screen.getByText(/1,200 views/)).toBeTruthy();
  expect(
    screen
      .getByRole("link", { name: "Offline gravity video fixture" })
      .getAttribute("href"),
  ).toContain("watch?v=aaaaaaaaaaa");
  expect(screen.getByText("Preprint / posted content")).toBeTruthy();
  expect(screen.getByText("Fixture Author")).toBeTruthy();
  expect(screen.getByText(/Source abstract fixture/)).toBeTruthy();
});
it("keeps failures recoverable without creating resources", async () => {
  vi.mocked(post).mockRejectedValueOnce(
    new Error("Resource request timed out"),
  );
  page();
  await screen.findByRole("button", { name: "Find resources" });
  await userEvent.click(screen.getByRole("button", { name: "Find resources" }));
  await screen.findByRole("alert");
  expect(screen.queryByText("LIVE RETRIEVAL")).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Find resources" }));
  await screen.findByText("LIVE RETRIEVAL");
  expect(post).toHaveBeenCalledTimes(2);
});
it("clears old topic results when selecting another topic", async () => {
  page();
  await screen.findByRole("button", { name: "Find resources" });
  await userEvent.click(screen.getByRole("button", { name: "Find resources" }));
  await screen.findByText("LIVE RETRIEVAL");
  await userEvent.click(screen.getByRole("button", { name: /Velocity/ }));
  await screen.findByRole("heading", { name: "Velocity" });
  expect(screen.queryByText("LIVE RETRIEVAL")).toBeNull();
  expect(
    screen.getByRole("link", { name: "Search Crossref" }).getAttribute("href"),
  ).toContain("Velocity");
});
it("handles empty documents, no topics, and invalid linked topics", async () => {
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
