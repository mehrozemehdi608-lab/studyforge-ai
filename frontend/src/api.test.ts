import { afterEach, describe, it, expect, vi } from "vitest";
import { api, post } from "./api";
afterEach(() => vi.unstubAllGlobals());
describe("REST client contract", () => {
  it.each([
    [408, "PDF processing timed out. Try a smaller text-based PDF."],
    [500, "PDF worker could not initialize. Contact the demo maintainer."],
    [503, "PDF processing capacity reached. Try a smaller file later."],
    [503, "The demo is processing another request. Retry shortly."],
  ])("preserves the backend PDF error for status %s", async (status, detail) => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue({
      ok: false, status, json: async () => ({ detail }),
    }));
    await expect(api("/documents", { method: "POST", body: new FormData() })).rejects.toThrow(detail);
  });
  it("surfaces backend validation errors to the student", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue({
          ok: false,
          json: async () => ({
            detail: "No usable text found. Scanned PDFs need OCR.",
          }),
        }),
    );
    await expect(api("/documents")).rejects.toThrow("Scanned PDFs need OCR");
  });
  it("does not show raw structured validation objects", async () => {
    vi.stubGlobal(
      "fetch",
      vi
        .fn()
        .mockResolvedValue({
          ok: false,
          json: async () => ({
            detail: [{ loc: ["body", "count"], msg: "out of range" }],
          }),
        }),
    );
    await expect(api("/quizzes")).rejects.toThrow("Please check your input");
  });
  it("sends quiz answers to the local API as JSON", async () => {
    const fetch = vi
      .fn()
      .mockResolvedValue({ ok: true, json: async () => ({ score: 100 }) });
    vi.stubGlobal("fetch", fetch);
    await expect(
      post("/quizzes/1/submit", { answers: { "p1-0": 0 } }),
    ).resolves.toEqual({ score: 100 });
    expect(fetch).toHaveBeenCalledWith(
      "/api/quizzes/1/submit",
      expect.objectContaining({
        method: "POST",
        body: JSON.stringify({ answers: { "p1-0": 0 } }),
      }),
    );
  });
});
