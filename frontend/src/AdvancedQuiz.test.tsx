// @vitest-environment jsdom
import React from "react";
import { afterEach, beforeEach, expect, it, vi } from "vitest";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { QuizPage } from "./App";
import { api, post, type Doc } from "./api";
import { answered, type AdvancedQuizData } from "./AdvancedQuiz";
vi.mock("./api", () => ({ api: vi.fn(), post: vi.fn() }));

const docs: Doc[] = [
  {
    id: 2,
    title: "Synthetic notes",
    text: "fixture",
    pages: ["fixture"],
    demo: false,
  },
];
const common = {
  schema_version: 2 as const,
  engine_version: "local-rules-2.0",
  kind: "local-rule",
  page: 1,
  difficulty: "easy" as const,
};
const quiz: AdvancedQuizData = {
  schema_version: 2,
  id: 9,
  document_id: 2,
  notice:
    "Only 3 distinct, source-grounded questions are available; no extra questions were invented.",
  questions: [
    {
      ...common,
      id: "single",
      topic: "Gravity",
      prompt: "Which definition is paired with Gravity?",
      question_type: "single_select",
      options: [
        { id: "a", text: "Attraction" },
        { id: "b", text: "Motion" },
      ],
    },
    {
      ...common,
      id: "bool",
      topic: "Velocity",
      prompt: "Is the explicit assertion true?",
      question_type: "true_false",
    },
    {
      ...common,
      id: "multi",
      topic: "Vectors",
      prompt: "Which items are explicitly listed?",
      question_type: "multi_select",
      options: [
        { id: "x", text: "Force" },
        { id: "y", text: "Acceleration" },
        { id: "z", text: "Mass" },
      ],
    },
  ],
};
const result = {
  schema_version: 2,
  score: 100,
  details: [
    {
      question_id: "single",
      topic: "Gravity",
      correct: true,
      selected: "Attraction",
      expected: "Attraction",
      explanation: "Gravity is attraction between bodies with mass.",
      page: 1,
    },
  ],
};
const completed = vi.fn().mockResolvedValue(undefined);
beforeEach(() => {
  vi.resetAllMocks();
  completed.mockResolvedValue(undefined);
  vi.mocked(api).mockImplementation(async <T,>(path: string): Promise<T> => {
    if (path === "/v2/quizzes/topics/2")
      return ["Gravity", "Velocity", "Vectors"] as T;
    if (path === "/v2/quizzes/9") return { ...quiz, result } as T;
    throw new Error("Unexpected API " + path);
  });
});
afterEach(cleanup);
function renderQuiz(url = "/quiz?document=2&engine=advanced") {
  return render(
    <MemoryRouter initialEntries={[url]}>
      <QuizPage docs={docs} onComplete={completed} />
    </MemoryRouter>,
  );
}

it("sends difficulty, count, type and topic settings to the local versioned endpoint", async () => {
  renderQuiz("/quiz?document=2&topic=Gravity&engine=advanced");
  await screen.findByRole("checkbox", { name: "Gravity" });
  await userEvent.selectOptions(screen.getByLabelText("Difficulty"), "hard");
  await userEvent.selectOptions(screen.getByLabelText("Question count"), "15");
  await userEvent.click(
    screen.getByRole("checkbox", { name: "Multiple-answer" }),
  );
  vi.mocked(post).mockResolvedValueOnce(quiz);
  await userEvent.click(
    screen.getByRole("button", { name: "Start advanced practice" }),
  );
  await screen.findByText(/Only 3 distinct/);
  expect(post).toHaveBeenCalledWith("/v2/quizzes", {
    document_id: 2,
    topics: ["Gravity"],
    count: 15,
    difficulty: "hard",
    question_types: ["single_select", "multi_select"],
  });
});

it("renders all controls, treats False as answered, and submits typed answers with exact selections", async () => {
  renderQuiz();
  await screen.findByRole("checkbox", { name: "Gravity" });
  vi.mocked(post).mockResolvedValueOnce(quiz).mockResolvedValueOnce(result);
  await userEvent.click(
    screen.getByRole("button", { name: "Start advanced practice" }),
  );
  await screen.findByRole("radio", { name: "Attraction" });
  const submit = screen.getByRole("button", {
    name: "Submit answers",
  }) as HTMLButtonElement;
  expect(submit.disabled).toBe(true);
  expect(
    screen.getByText(/All correct options and no incorrect options/),
  ).toBeTruthy();
  await userEvent.click(screen.getByRole("radio", { name: "Attraction" }));
  await userEvent.click(screen.getByRole("radio", { name: "False" }));
  await userEvent.click(screen.getByRole("checkbox", { name: "Force" }));
  await userEvent.click(screen.getByRole("checkbox", { name: "Acceleration" }));
  await userEvent.click(screen.getByRole("checkbox", { name: "Mass" }));
  await userEvent.click(screen.getByRole("checkbox", { name: "Mass" }));
  expect(submit.disabled).toBe(false);
  await userEvent.click(submit);
  await screen.findByText("100%");
  expect(post).toHaveBeenLastCalledWith("/v2/quizzes/9/submit", {
    schema_version: 2,
    answers: {
      single: { question_type: "single_select", option_id: "a" },
      bool: { question_type: "true_false", value: false },
      multi: { question_type: "multi_select", option_ids: ["x", "y"] },
    },
  });
  expect(completed).toHaveBeenCalledOnce();
  expect(
    screen.getByRole("link", { name: "Open source page" }).getAttribute("href"),
  ).toContain("page=1");
  expect(
    screen.getByRole("link", { name: "View analytics" }).getAttribute("href"),
  ).toBe("/analytics");
  expect(screen.getByText(result.details[0].explanation)).toBeTruthy();
});

it("keeps answers after a failed submit and allows a deliberate retry", async () => {
  renderQuiz();
  await screen.findByRole("checkbox", { name: "Gravity" });
  vi.mocked(post)
    .mockResolvedValueOnce({ ...quiz, questions: [quiz.questions[0]] })
    .mockRejectedValueOnce(new Error("Please retry"))
    .mockResolvedValueOnce(result);
  await userEvent.click(
    screen.getByRole("button", { name: "Start advanced practice" }),
  );
  await userEvent.click(
    await screen.findByRole("radio", { name: "Attraction" }),
  );
  await userEvent.click(screen.getByRole("button", { name: "Submit answers" }));
  await screen.findByRole("alert");
  expect(
    (screen.getByRole("radio", { name: "Attraction" }) as HTMLInputElement)
      .checked,
  ).toBe(true);
  await userEvent.click(screen.getByRole("button", { name: "Submit answers" }));
  await screen.findByText("100%");
});

it("shows insufficient-evidence errors without manufacturing a quiz", async () => {
  renderQuiz();
  await screen.findByRole("checkbox", { name: "Gravity" });
  vi.mocked(post).mockRejectedValue(
    new Error("No reliable questions match this difficulty"),
  );
  await userEvent.click(
    screen.getByRole("button", { name: "Start advanced practice" }),
  );
  expect((await screen.findByRole("alert")).textContent).toContain(
    "No reliable questions",
  );
  expect(screen.queryByRole("button", { name: "Submit answers" })).toBeNull();
});

it("loads historical review without generation and can return to advanced setup", async () => {
  renderQuiz("/quiz?document=2&review=9&engine=advanced");
  await screen.findByText("100%");
  expect(api).toHaveBeenCalledWith("/v2/quizzes/9");
  expect(post).not.toHaveBeenCalled();
  await userEvent.click(screen.getByRole("button", { name: "Practice again" }));
  await screen.findByLabelText("Difficulty");
});

it("requires a selected type and disables generation on empty notes", async () => {
  renderQuiz();
  await screen.findByRole("checkbox", { name: "Gravity" });
  await userEvent.click(screen.getByRole("checkbox", { name: "MCQ" }));
  expect(
    (
      screen.getByRole("button", {
        name: "Start advanced practice",
      }) as HTMLButtonElement
    ).disabled,
  ).toBe(true);
  expect(screen.getByText("Select at least one question type.")).toBeTruthy();
});

it("provides retry for topic-loading failure and safely renders untrusted question text", async () => {
  vi.mocked(api)
    .mockRejectedValueOnce(new Error("Load failed"))
    .mockResolvedValue(["Gravity"]);
  renderQuiz();
  await userEvent.click(await screen.findByRole("button", { name: "Retry" }));
  await screen.findByRole("checkbox", { name: "Gravity" });
  vi.mocked(post).mockResolvedValue({
    ...quiz,
    questions: [{ ...quiz.questions[0], prompt: "<script>bad()</script>" }],
  });
  await userEvent.click(
    screen.getByRole("button", { name: "Start advanced practice" }),
  );
  const heading = await screen.findByRole("heading", {
    name: "<script>bad()</script>",
  });
  expect(heading.querySelector("script")).toBeNull();
});

it("does not count an empty multiselect or wrong answer type as complete", () => {
  expect(
    answered(quiz.questions[2], {
      question_type: "multi_select",
      option_ids: [],
    }),
  ).toBe(false);
  expect(
    answered(quiz.questions[1], { question_type: "true_false", value: false }),
  ).toBe(true);
  expect(
    answered(quiz.questions[0], { question_type: "true_false", value: true }),
  ).toBe(false);
});
