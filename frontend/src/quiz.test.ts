import { describe, it, expect } from "vitest";
import { canSubmit, formatScore } from "./quiz";
describe("quiz submission", () => {
  it("requires an answer for each question including option zero", () => {
    expect(canSubmit(["a", "b"], { a: 0 })).toBe(false);
    expect(canSubmit(["a", "b"], { a: 0, b: 1 })).toBe(true);
  });
  it("shows an honest empty state before attempts", () => {
    expect(formatScore(0, 0)).toBe("—");
    expect(formatScore(80, 1)).toBe("80%");
  });
});
