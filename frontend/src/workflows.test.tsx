// @vitest-environment jsdom
import React from "react";
import { afterEach, beforeEach, describe, it, expect, vi } from "vitest";
import { render, screen, waitFor, cleanup } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QuizPage, SettingsPage, Concepts } from "./App";
import { api, post, type Doc } from "./api";
vi.mock("./api", () => ({ api: vi.fn(), post: vi.fn() }));
const docs: Doc[] = [
  { id: 1, title: "Demo notes", text: "demo", pages: ["demo"], demo: true },
  {
    id: 2,
    title: "Uploaded physics",
    text: "notes",
    pages: ["notes"],
    demo: false,
  },
];
const concepts = [
  {
    id: "a",
    topic: "Gravity",
    definition: "Attraction between bodies with mass.",
    excerpt: "Gravity is Attraction between bodies with mass.",
    page: 1,
  },
  {
    id: "b",
    topic: "Velocity",
    definition: "Rate of change of displacement.",
    excerpt: "Velocity is Rate of change of displacement.",
    page: 1,
  },
];
let available = ["Gravity", "Velocity"];
beforeEach(() => {
  vi.resetAllMocks();
  available = ["Gravity", "Velocity"];
  vi.mocked(api).mockImplementation(async <T,>(path: string): Promise<T> => {
    if (path.endsWith("/quiz-topics")) return available as T;
    if (path.endsWith("/concepts")) return concepts as T;
    if (path === "/settings")
      return {
        provider: "MOCK",
        status: "Ready",
        description: "Deterministic text rules",
      } as T;
    throw new Error("Unexpected API " + path);
  });
});
afterEach(cleanup);
function quiz(url = "/quiz?document=2") {
  return render(
    <MemoryRouter initialEntries={[url]}>
      <QuizPage docs={docs} onComplete={vi.fn().mockResolvedValue(undefined)} />
    </MemoryRouter>,
  );
}

describe("Quiz workflow", () => {
  it("blocks quizzes with insufficient structured text and explains why", async () => {
    available = [];
    quiz();
    await screen.findByText(/Not enough structured information/);
    expect(
      (
        screen.getByRole("button", {
          name: "Start practice",
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(true);
    expect(
      screen
        .getByRole("link", { name: /Use bundled demo notes/ })
        .getAttribute("href"),
    ).toBe("/quiz?document=1");
  });
  it("caps the visible session size to reliable questions and retains the requested topic", async () => {
    quiz("/quiz?document=2&topic=Gravity");
    await screen.findByText(/1 reliable question available/);
    expect(
      (screen.getByRole("checkbox", { name: "Gravity" }) as HTMLInputElement)
        .checked,
    ).toBe(true);
    vi.mocked(post).mockResolvedValue({
      id: 10,
      document_id: 2,
      questions: [
        {
          id: "a",
          topic: "Gravity",
          prompt: "Which definition matches Gravity?",
          options: [
            "Attraction between bodies with mass.",
            "Rate of change of displacement.",
          ],
        },
      ],
    });
    await userEvent.click(
      screen.getByRole("button", { name: "Start practice" }),
    );
    await screen.findByRole("radiogroup");
    expect(post).toHaveBeenCalledWith("/quizzes", {
      document_id: 2,
      topics: ["Gravity"],
      count: 5,
    });
  });
  it("requires answers, saves the selected index, and shows source explanations", async () => {
    const completed = vi.fn().mockResolvedValue(undefined);
    render(
      <MemoryRouter initialEntries={["/quiz?document=2"]}>
        <QuizPage docs={docs} onComplete={completed} />
      </MemoryRouter>,
    );
    await screen.findByText(/2 reliable questions available/);
    vi.mocked(post).mockResolvedValueOnce({
      id: 10,
      document_id: 2,
      questions: [
        {
          id: "a",
          topic: "Gravity",
          prompt: "Which definition matches Gravity?",
          options: [
            "Wrong source definition",
            "Attraction between bodies with mass.",
          ],
        },
      ],
    });
    await userEvent.click(
      screen.getByRole("button", { name: "Start practice" }),
    );
    await screen.findByRole("radiogroup");
    expect(
      (
        screen.getByRole("button", {
          name: "Submit answers",
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(true);
    await userEvent.click(
      screen.getByRole("radio", { name: /Wrong source definition/ }),
    );
    vi.mocked(post).mockResolvedValueOnce({
      score: 0,
      details: [
        {
          topic: "Gravity",
          correct: false,
          selected: "Wrong source definition",
          expected: concepts[0].definition,
          explanation: concepts[0].excerpt,
          page: 1,
        },
      ],
    });
    await userEvent.click(
      screen.getByRole("button", { name: "Submit answers" }),
    );
    await screen.findByText("REVIEW THIS");
    expect(post).toHaveBeenLastCalledWith("/quizzes/10/submit", {
      answers: { a: 0 },
    });
    expect(screen.getByText(concepts[0].excerpt)).toBeTruthy();
    expect(screen.getByText(/Expected: Attraction/)).toBeTruthy();
    expect(
      screen
        .getByRole("link", { name: "Review source concepts" })
        .getAttribute("href"),
    ).toBe("/concepts?document=2&topic=Gravity");
    expect(completed).toHaveBeenCalledTimes(1);
  });
  it("shows a failed submission and allows retry without losing selected answers", async () => {
    quiz();
    await screen.findByText(/2 reliable questions available/);
    vi.mocked(post).mockResolvedValueOnce({
      id: 10,
      document_id: 2,
      questions: [
        {
          id: "a",
          topic: "Gravity",
          prompt: "Choose Gravity",
          options: ["First", "Second"],
        },
      ],
    });
    await userEvent.click(
      screen.getByRole("button", { name: "Start practice" }),
    );
    await screen.findByRole("radiogroup");
    await userEvent.click(screen.getByRole("radio", { name: /First/ }));
    vi.mocked(post).mockRejectedValueOnce(
      new Error("Connection interrupted. Try again."),
    );
    await userEvent.click(
      screen.getByRole("button", { name: "Submit answers" }),
    );
    await screen.findByRole("alert");
    expect(
      (screen.getByRole("radio", { name: /First/ }) as HTMLInputElement)
        .checked,
    ).toBe(true);
    expect(
      (
        screen.getByRole("button", {
          name: "Submit answers",
        }) as HTMLButtonElement
      ).disabled,
    ).toBe(false);
  });
  it("updates the document when following a new query link on the same page", async () => {
    quiz("/quiz?document=2");
    await screen.findByText(/2 reliable questions available/);
    await userEvent.click(
      screen.getByRole("link", { name: /Use bundled demo notes/ }),
    );
    await waitFor(() =>
      expect(api).toHaveBeenCalledWith("/documents/1/quiz-topics"),
    );
    expect(
      (
        screen.getByRole("combobox", {
          name: "Lecture notes",
        }) as HTMLSelectElement
      ).value,
    ).toBe("1");
  });
  it("loads saved quiz review without creating or resubmitting a quiz", async () => {
    const normal = vi.mocked(api).getMockImplementation()!;
    vi.mocked(api).mockImplementation(async <T,>(path: string): Promise<T> =>
      path === "/quizzes/7"
        ? ({
            id: 7,
            document_id: 2,
            questions: [],
            result: {
              score: 100,
              details: [
                {
                  topic: "Gravity",
                  correct: true,
                  selected: concepts[0].definition,
                  expected: concepts[0].definition,
                  explanation: concepts[0].excerpt,
                  page: 1,
                },
              ],
            },
          } as T)
        : ((await normal(path)) as T),
    );
    quiz("/quiz?document=2&review=7");
    await screen.findByText(/SAVED QUIZ REVIEW/);
    expect(screen.getByText("100%")).toBeTruthy();
    expect(post).not.toHaveBeenCalled();
  });
});

describe("Demo reset", () => {
  it("requires confirmation, can cancel, and refreshes after a successful reset", async () => {
    const refresh = vi.fn().mockResolvedValue(undefined);
    render(
      <MemoryRouter>
        <SettingsPage onReset={refresh} />
      </MemoryRouter>,
    );
    await screen.findByText("MOCK");
    await userEvent.click(
      screen.getByRole("button", { name: "Reset demo progress" }),
    );
    expect(post).not.toHaveBeenCalled();
    await userEvent.click(screen.getByRole("button", { name: "Cancel" }));
    expect(
      screen.queryByRole("button", { name: "Confirm reset demo progress" }),
    ).toBeNull();
    await userEvent.click(
      screen.getByRole("button", { name: "Reset demo progress" }),
    );
    vi.mocked(post).mockResolvedValue({ reset_quizzes: 3 });
    await userEvent.click(
      screen.getByRole("button", { name: "Confirm reset demo progress" }),
    );
    await screen.findByText(/Reset 3 demo quiz records/);
    expect(post).toHaveBeenCalledWith("/demo/reset", { confirm: true });
    expect(refresh).toHaveBeenCalledTimes(1);
  });
});

describe("Untrusted source rendering", () => {
  it("renders PDF excerpts as text rather than executable HTML", async () => {
    vi.mocked(api).mockImplementation(async <T,>(path: string): Promise<T> =>
      path.endsWith("/quiz-topics")
        ? ([] as T)
        : ([
            { ...concepts[0], excerpt: '<img src=x onerror="alert(1)">' },
          ] as T),
    );
    const { container } = render(
      <MemoryRouter>
        <Concepts docs={docs} />
      </MemoryRouter>,
    );
    await screen.findByText('<img src=x onerror="alert(1)">');
    expect(container.querySelector("img")).toBeNull();
  });
});
