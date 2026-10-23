// @vitest-environment jsdom
import React from "react";
import { beforeEach, afterEach, it, expect, vi } from "vitest";
import {
  render,
  screen,
  within,
  cleanup,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import App from "./App";
import Source from "./Source";
import Discover from "./Discover";
import { DemoContext, readPreference, savePreference } from "./demo";
import { api, post, type Doc } from "./api";
vi.mock("./api", () => ({ api: vi.fn(), post: vi.fn() }));
const docs: Doc[] = [
  {
    id: 1,
    title: "Fixture sample",
    text: "First page\nSecond page",
    pages: ["First page <script>untrusted</script>", "Second page"],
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
  recommendations: [],
};
beforeEach(() => {
  localStorage.clear();
  sessionStorage.clear();
  vi.resetAllMocks();
  vi.mocked(post).mockResolvedValue({
    document_id: 1,
    topic: "Gravity",
    reason: "",
    research: {
      items: [],
      status: "disabled",
      notice: "",
      search_url: "",
      fetched_at: null,
    },
    youtube: {
      items: [],
      status: "disabled",
      notice: "",
      search_url: "",
      fetched_at: null,
    },
  });
  vi.mocked(api).mockImplementation(async <T,>(path: string): Promise<T> => {
    if (path === "/documents") return docs as T;
    if (path === "/analytics") return stats as T;
    if (path === "/settings") return { provider: "MOCK", status: "Ready" } as T;
    if (path.startsWith("/discover/topics"))
      return {
        document_id: 1,
        notice: "",
        topics: [
          {
            topic: "Gravity",
            reason: "Review recent incorrect answers.",
            weak: true,
            recent_accuracy: 0,
          },
        ],
      } as T;
    if (path.endsWith("/concepts") || path.endsWith("/quiz-topics"))
      return [] as T;
    throw new Error("Unexpected test API " + path);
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
it("offers an optional welcome, respects Skip Tour, and can replay it", async () => {
  app();
  await screen.findByRole("region", { name: "Welcome to StudyForge" });
  expect(
    screen.queryByRole("region", { name: "Guided walkthrough" }),
  ).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Skip Tour" }));
  expect(localStorage.getItem("studyforge.tour.seen")).toBe("true");
  await userEvent.click(screen.getByRole("button", { name: "Guided tour" }));
  await screen.findByRole("region", { name: "Guided walkthrough" });
  expect(screen.getByRole("region", { name: "Demo mode" })).toBeTruthy();
  await userEvent.keyboard("{Escape}");
  expect(
    screen.queryByRole("region", { name: "Guided walkthrough" }),
  ).toBeNull();
  expect(document.activeElement).toBe(
    screen.getByRole("button", { name: "Guided tour" }),
  );
  expect(post).not.toHaveBeenCalled();
});

it("welcomes public visitors without provider badges or technical card details", async () => {
  const normal = vi.mocked(api).getMockImplementation()!;
  vi.mocked(api).mockImplementation(async <T,>(path: string) =>
    path === "/settings"
      ? ({ provider: "MOCK", status: "Ready", public_demo: true } as T)
      : ((await normal(path)) as T),
  );
  app();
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
    /MOCK|PROVIDER|NVIDIA|Nebius|4 MB|20 pages|100,000|quiz records/,
  );
  const header = screen.getByRole("banner");
  expect(header.textContent).not.toMatch(/PROVIDER/);
  expect(
    within(header).getByRole("button", { name: "Guided tour" }),
  ).toBeTruthy();
  const upload = screen
    .getByLabelText("Upload PDF notes")
    .closest(".upload-control")!;
  expect(upload.textContent).toContain(
    "Up to 4 MB · 20 pages · 100,000 characters",
  );
  expect(post).not.toHaveBeenCalled();
});

it("shows the unchanged local PDF limits beside document upload controls", async () => {
  app("/documents");
  await screen.findByText("Fixture sample");
  for (const input of screen.getAllByLabelText("Upload PDF notes"))
    expect(input.closest(".upload-control")?.textContent).toContain(
      "Up to 10 MB · 200 pages · 2,000,000 characters",
    );
});

it("rejects an oversized public PDF before sending its contents", async () => {
  const normal = vi.mocked(api).getMockImplementation()!;
  vi.mocked(api).mockImplementation(async <T,>(path: string) =>
    path === "/settings"
      ? ({ provider: "MOCK", status: "Ready", public_demo: true } as T)
      : ((await normal(path)) as T),
  );
  app();
  await screen.findByRole("region", { name: "Your learning workspace" });
  const input = screen.getAllByLabelText("Upload PDF notes")[0];
  const file = new File([new Uint8Array(4 * 1024 * 1024 + 1)], "large.pdf", {
    type: "application/pdf",
  });
  await userEvent.upload(input, file);
  await screen.findByText(/PDF exceeds the 4 MB limit/);
  expect(
    vi.mocked(api).mock.calls.filter(([, init]) => init?.method === "POST"),
  ).toHaveLength(0);
});

it.each([2 * 1024 * 1024 + 1, 4 * 1024 * 1024 - 1, 4 * 1024 * 1024])(
  "accepts a public PDF of %i bytes and sends it as multipart FormData",
  async (size) => {
    const normal = vi.mocked(api).getMockImplementation()!;
    vi.mocked(api).mockImplementation(
      async <T,>(path: string, init?: RequestInit) => {
        if (path === "/settings")
          return { provider: "MOCK", status: "Ready", public_demo: true } as T;
        if (path === "/documents" && init?.method === "POST")
          return { ...docs[0], id: 2, title: "boundary.pdf", demo: false } as T;
        return (await normal(path, init)) as T;
      },
    );
    app();
    const notice = await screen.findByRole("region", {
      name: "Your learning workspace",
    });
    expect(notice.textContent).not.toMatch(/4 MB|MOCK|NVIDIA|Nebius/);
    expect(
      screen.getByText("Up to 4 MB · 20 pages · 100,000 characters"),
    ).toBeTruthy();
    const file = new File([new Uint8Array(size)], "boundary.pdf", {
      type: "application/pdf",
    });
    await userEvent.upload(
      screen.getAllByLabelText("Upload PDF notes")[0],
      file,
    );
    await screen.findByText(/Uploaded boundary.pdf/);
    const calls = vi
      .mocked(api)
      .mock.calls.filter(([, init]) => init?.method === "POST");
    expect(calls).toHaveLength(1);
    const request = calls[0][1]!;
    expect(request.body).toBeInstanceOf(FormData);
    expect((request.body as FormData).get("file")).toBe(file);
    expect(request.headers).toBeUndefined(); // Browser supplies the multipart boundary.
  },
);

it("confirms visitor-only sample reset and refreshes its actual statistics", async () => {
  const normal = vi.mocked(api).getMockImplementation()!;
  vi.mocked(api).mockImplementation(async <T,>(path: string) =>
    path === "/settings"
      ? ({ provider: "MOCK", status: "Ready", public_demo: true } as T)
      : ((await normal(path)) as T),
  );
  vi.mocked(post).mockResolvedValue({ reset_quizzes: 1 });
  app();
  await screen.findByRole("region", { name: "Your learning workspace" });
  await userEvent.click(screen.getByRole("link", { name: "Settings" }));
  await screen.findByText(/Reset affects only this visitor/);
  await userEvent.click(
    screen.getByRole("button", { name: "Reset demo progress" }),
  );
  expect(post).not.toHaveBeenCalled();
  await userEvent.click(
    screen.getByRole("button", { name: "Confirm reset demo progress" }),
  );
  await screen.findByText(/Reset 1 demo quiz records/);
  expect(post).toHaveBeenCalledWith("/demo/reset", { confirm: true });
});
it("walks all seven steps, goes back, and never submits or resets study data", async () => {
  app();
  await screen.findByRole("button", { name: "Take a quick tour" });
  await userEvent.click(
    screen.getByRole("button", { name: "Take a quick tour" }),
  );
  const tour = screen.getByRole("region", { name: "Guided walkthrough" });
  await userEvent.click(within(tour).getByRole("button", { name: "Next" }));
  expect(
    within(tour).getByRole("heading", { name: "Explore grounded concepts" }),
  ).toBeTruthy();
  await userEvent.click(within(tour).getByRole("button", { name: "Back" }));
  expect(
    within(tour).getByRole("heading", {
      name: "Start with your lecture notes",
    }),
  ).toBeTruthy();
  for (const title of [
    "Explore grounded concepts",
    "Put understanding into practice",
    "See your actual progress",
    "Know what to review next",
    "Find another perspective",
    "A transparent demonstration",
  ]) {
    await userEvent.click(within(tour).getByRole("button", { name: "Next" }));
    expect(within(tour).getByRole("heading", { name: title })).toBeTruthy();
  }
  await userEvent.click(
    within(tour).getByRole("button", { name: "Finish tour" }),
  );
  expect(
    screen.queryByRole("region", { name: "Guided walkthrough" }),
  ).toBeNull();
  expect(
    vi
      .mocked(post)
      .mock.calls.every(
        ([path, body]) =>
          path === "/discover/search" &&
          (body as { demo?: boolean }).demo === true,
      ),
  ).toBe(true);
  expect(screen.getByRole("region", { name: "Demo mode" })).toBeTruthy();
});
it("starts and exits demo without touching quiz records", async () => {
  app();
  await screen.findByRole("button", { name: "Start demo" });
  await userEvent.click(screen.getByRole("button", { name: "Start demo" }));
  expect(sessionStorage.getItem("studyforge.demo")).toBe("true");
  expect(
    screen.queryByRole("region", { name: "Welcome to StudyForge" }),
  ).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "Exit demo" }));
  expect(sessionStorage.getItem("studyforge.demo")).toBe("false");
  expect(post).not.toHaveBeenCalled();
});
it("uses a backend-enforced demo flag for automatic topic research", async () => {
  vi.mocked(post).mockResolvedValue({
    document_id: 1,
    topic: "Gravity",
    reason: "",
    youtube: {
      items: [],
      status: "disabled",
      notice: "DEMO MODE: external lookup is off.",
      search_url: "https://www.youtube.com/",
      fetched_at: null,
    },
    research: {
      items: [],
      status: "disabled",
      notice: "DEMO MODE: external lookup is off.",
      search_url: "https://search.crossref.org/",
      fetched_at: null,
    },
  });
  render(
    <MemoryRouter>
      <DemoContext.Provider value={true}>
        <Discover docs={docs} />
      </DemoContext.Provider>
    </MemoryRouter>,
  );
  await waitFor(() =>
    expect(post).toHaveBeenCalledWith("/discover/search", {
      document_id: 1,
      topic: "Gravity",
      demo: true,
    }),
  );
  expect(screen.getByText(/DEMO MODE · Explore sample notes/)).toBeTruthy();
});
it("navigates original source pages and preserves topic-specific study links", async () => {
  render(
    <MemoryRouter initialEntries={["/source?document=1&page=2&topic=Gravity"]}>
      <Source docs={docs} stats={null} />
    </MemoryRouter>,
  );
  expect(
    screen.getByLabelText("Extracted source text, page 2").textContent,
  ).toBe("Second page");
  expect(
    screen.getByRole("link", { name: "Practice topic" }).getAttribute("href"),
  ).toBe("/quiz?document=1&topic=Gravity");
  expect(
    screen
      .getByRole("link", { name: "Discover Resources" })
      .getAttribute("href"),
  ).toBe("/discover?document=1&topic=Gravity");
  await userEvent.click(screen.getByRole("button", { name: "Previous" }));
  expect(
    screen.getByLabelText("Extracted source text, page 1").textContent,
  ).toContain("<script>untrusted</script>");
  expect(document.querySelector("script")).toBeNull();
});
it("handles missing sources and invalid page links honestly", () => {
  const view = render(
    <MemoryRouter initialEntries={["/source?document=999"]}>
      <Source docs={docs} stats={null} />
    </MemoryRouter>,
  );
  expect(screen.getByText("Source document not found")).toBeTruthy();
  view.unmount();
  render(
    <MemoryRouter initialEntries={["/source?document=1&page=900"]}>
      <Source docs={docs} stats={null} />
    </MemoryRouter>,
  );
  expect(screen.getByRole("status").textContent).toContain("Showing page 1");
});
it("does not silently override NEBIUS and advertises its configuration state", async () => {
  sessionStorage.setItem("studyforge.demo", "true");
  const normal = vi.mocked(api).getMockImplementation()!;
  vi.mocked(api).mockImplementation(async <T,>(path: string) =>
    path === "/settings"
      ? ({ provider: "NEBIUS", status: "NotConfigured" } as T)
      : ((await normal(path)) as T),
  );
  app();
  await screen.findByRole("button", { name: "Start demo" });
  expect(
    (screen.getByRole("button", { name: "Start demo" }) as HTMLButtonElement)
      .disabled,
  ).toBe(true);
  expect(screen.queryByRole("region", { name: "Demo mode" })).toBeNull();
  expect(sessionStorage.getItem("studyforge.demo")).toBe("false");
});
it("survives blocked browser preference storage", () => {
  const get = vi.spyOn(Storage.prototype, "getItem").mockImplementation(() => {
    throw new Error("blocked");
  });
  const set = vi.spyOn(Storage.prototype, "setItem").mockImplementation(() => {
    throw new Error("blocked");
  });
  expect(readPreference("key")).toBe(false);
  expect(() => savePreference("key", true)).not.toThrow();
  get.mockRestore();
  set.mockRestore();
});
it("closes mobile navigation with Escape and restores its toggle focus", async () => {
  app();
  await screen.findByRole("button", { name: "Start demo" });
  const toggle = screen.getByRole("button", { name: "Toggle navigation" });
  await userEvent.click(toggle);
  expect(toggle.getAttribute("aria-expanded")).toBe("true");
  await userEvent.keyboard("{Escape}");
  expect(toggle.getAttribute("aria-expanded")).toBe("false");
  expect(document.activeElement).toBe(toggle);
});

it("labels temporary visitor isolation and permits uploads and visitor-only reset", async () => {
  const normal = vi.mocked(api).getMockImplementation()!;
  vi.mocked(api).mockImplementation(async <T,>(path: string) =>
    path === "/settings"
      ? ({ provider: "MOCK", status: "Ready", public_demo: true } as T)
      : ((await normal(path)) as T),
  );
  app();
  await screen.findByRole("region", { name: "Your learning workspace" });
  expect(screen.queryByText("LOCAL & PRIVATE")).toBeNull();
  expect(screen.getByText("Temporary visitor progress")).toBeTruthy();
  for (const input of screen.getAllByLabelText("Upload PDF notes"))
    expect((input as HTMLInputElement).disabled).toBe(false);
  await userEvent.click(screen.getByRole("link", { name: "Settings" }));
  await waitFor(() =>
    expect(
      (
        screen.getByRole("button", {
          name: "Reset demo progress",
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(false),
  );
  expect(post).not.toHaveBeenCalled();
});
