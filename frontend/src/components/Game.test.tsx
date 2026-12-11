import { render, screen, fireEvent, waitFor } from "@testing-library/react";
import { describe, it, expect, vi, beforeEach } from "vitest";
import Game from "./Game";
import apiService from "@/api/apiService";
import { TriviaSessionState } from "@/types";

vi.mock("@/api/apiService", () => ({
  default: {
    session: {
      getState: vi.fn(),
      start: vi.fn(),
      answer: vi.fn(),
      next: vi.fn(),
      menu: vi.fn(),
    },
    reports: {
      submitIssue: vi.fn(),
    },
  },
}));

const menuSession: TriviaSessionState = {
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
  high_scores: { capital: 12, country: 7 },
  available_topics: [
    { topic: "Formula 1", label: "F1 🏎️" },
    { topic: "English Premier League", label: "English Premier League ⚽" },
    { topic: "Caribbean History", label: "Caribbean History 🏖️" },
  ],
  knowledge_cutoff: "January 2025",
};

const playingSession: TriviaSessionState = {
  ...menuSession,
  status_state: "playing",
  game_mode: "capital",
  current_question_number: 1,
  total_count: 20,
  current_question: {
    prompt: "What is the capital of Dominica?",
    input_type: "text",
    options: [],
    report_country_name: "Dominica",
    report_question_id: null,
  },
};

const answeredSession: TriviaSessionState = {
  ...playingSession,
  score: 1,
  answered_count: 1,
  accuracy_percentage: 100,
  is_answered: true,
  last_result: {
    type: "correct",
    message: "Correct! Roseau is the capital of Dominica.",
    fun_fact: "Dominica is known as the Nature Isle of the Caribbean.",
    country_name: "Dominica",
  },
};

const gameOverSession: TriviaSessionState = {
  ...menuSession,
  status_state: "game_over",
  game_mode: "capital",
  score: 15,
  current_question_number: 20,
  total_count: 20,
  answered_count: 20,
  accuracy_percentage: 75,
  is_game_over: true,
  high_scores: { capital: 15, country: 7 },
};

describe("Game Component (Dumb Client)", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("renders server-provided menu, high scores, and AI topics", async () => {
    vi.mocked(apiService.session.getState).mockResolvedValueOnce({
      data: menuSession,
      error: null,
      status: 200,
    });

    render(<Game />);

    expect(await screen.findByText("Choose a Game Mode")).toBeTruthy();
    expect(screen.getByText("(High Score: 12)")).toBeTruthy();
    expect(screen.getByText("(High Score: 7)")).toBeTruthy();
    expect(screen.getByText("F1 🏎️")).toBeTruthy();
    expect(screen.getByText("English Premier League ⚽")).toBeTruthy();
    expect(screen.getByText("Caribbean History 🏖️")).toBeTruthy();
  });

  it("delegates start, answer submission, and next question to server session API", async () => {
    vi.mocked(apiService.session.getState).mockResolvedValueOnce({
      data: menuSession,
      error: null,
      status: 200,
    });
    vi.mocked(apiService.session.start).mockResolvedValueOnce({
      data: playingSession,
      error: null,
      status: 200,
    });
    vi.mocked(apiService.session.answer).mockResolvedValueOnce({
      data: answeredSession,
      error: null,
      status: 200,
    });
    vi.mocked(apiService.session.next).mockResolvedValueOnce({
      data: gameOverSession,
      error: null,
      status: 200,
    });

    render(<Game />);
    fireEvent.click(await screen.findByText(/Guess the Capital/));

    expect(
      await screen.findByText("What is the capital of Dominica?"),
    ).toBeTruthy();
    expect(apiService.session.start).toHaveBeenCalledWith("capital", undefined);

    const input = screen.getByPlaceholderText("Type your answer...");
    fireEvent.change(input, { target: { value: "Roseau" } });
    fireEvent.click(screen.getByRole("button", { name: "Submit" }));

    expect(
      await screen.findByText("Correct! Roseau is the capital of Dominica."),
    ).toBeTruthy();
    expect(
      screen.getByText("Dominica is known as the Nature Isle of the Caribbean."),
    ).toBeTruthy();
    expect(apiService.session.answer).toHaveBeenCalledWith("Roseau", false);

    fireEvent.click(screen.getByRole("button", { name: "Next Question" }));

    await waitFor(() => {
      expect(screen.getByText("Game Over!")).toBeTruthy();
    });
    expect(screen.getByText("Your final score is: 15 / 20")).toBeTruthy();
    expect(screen.getByText("Accuracy: 75%")).toBeTruthy();
    expect(screen.getByText("High Score: 15")).toBeTruthy();
  });
});
