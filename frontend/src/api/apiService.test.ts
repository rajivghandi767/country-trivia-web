import { describe, it, expect, vi, beforeEach, afterEach } from "vitest";
import apiService, { resetCsrfTokenCache } from "./apiService";
import { TriviaSessionState } from "@/types";

const mockFetch = vi.fn<typeof fetch>();
vi.stubGlobal("fetch", mockFetch);

const baseSessionState: TriviaSessionState = {
  status_state: "menu",
  game_mode: null,
  topic: null,
  score: 0,
  current_question_number: 0,
  total_count: 0,
  answered_count: 0,
  accuracy_percentage: 0,
  is_answered: false,
  is_game_over: false,
  current_question: null,
  last_result: null,
  high_scores: { capital: 0, country: 0 },
  available_topics: [
    { topic: "Formula 1", label: "F1 🏎️" },
    { topic: "English Premier League", label: "English Premier League ⚽" },
    { topic: "Caribbean History", label: "Caribbean History 🏖️" },
  ],
  knowledge_cutoff: "January 2025",
  csrf_token: "test-csrf-token",
};

describe("apiService.session", () => {
  beforeEach(() => {
    vi.stubEnv("VITE_API_URL", "http://localhost:8000");
    mockFetch.mockReset();
    resetCsrfTokenCache();
  });

  afterEach(() => {
    vi.unstubAllEnvs();
  });

  it("getState sends credentials and caches csrf_token for subsequent POSTs", async () => {
    mockFetch
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: () => Promise.resolve(baseSessionState),
      } as Response)
      .mockResolvedValueOnce({
        ok: true,
        status: 200,
        json: () =>
          Promise.resolve({
            ...baseSessionState,
            status_state: "playing",
            game_mode: "capital",
          }),
      } as Response);

    const stateResp = await apiService.session.getState();
    expect(stateResp.data?.status_state).toBe("menu");
    expect(mockFetch).toHaveBeenNthCalledWith(
      1,
      expect.stringContaining("/api/session/"),
      expect.objectContaining({ credentials: "include" }),
    );

    const startResp = await apiService.session.start("capital");
    expect(startResp.data?.game_mode).toBe("capital");
    expect(mockFetch).toHaveBeenNthCalledWith(
      2,
      expect.stringContaining("/api/session/start/"),
      expect.objectContaining({
        method: "POST",
        credentials: "include",
        body: JSON.stringify({ mode: "capital" }),
        headers: expect.objectContaining({
          "X-CSRFToken": "test-csrf-token",
        }) as Record<string, string>,
      }),
    );
  });

  it("answer submits user_answer and is_skipped flag", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: true,
      status: 200,
      json: () =>
        Promise.resolve({
          ...baseSessionState,
          status_state: "playing",
          game_mode: "capital",
          is_answered: true,
        }),
    } as Response);

    const result = await apiService.session.answer("", true);
    expect(result.data?.is_answered).toBe(true);
    expect(mockFetch).toHaveBeenCalledWith(
      expect.stringContaining("/api/session/answer/"),
      expect.objectContaining({
        method: "POST",
        credentials: "include",
        body: JSON.stringify({ user_answer: "", is_skipped: true }),
      }),
    );
  });

  it("surfaces backend error message on non-OK JSON responses", async () => {
    mockFetch.mockResolvedValueOnce({
      ok: false,
      status: 400,
      json: () => Promise.resolve({ error: "Invalid game mode." }),
    } as Response);

    const result = await apiService.session.start("ai-quiz", "Unknown");
    expect(result.data).toBeNull();
    expect(result.error).toBe("Invalid game mode.");
    expect(result.status).toBe(400);
  });
});
