import { API_TIMEOUT_MS } from "@/constants";
import {
  ApiResponse,
  Country,
  AIAnswerResponse,
  AIQuestion,
  AIQuizAnswerResponse,
  GameMode,
  BugReportPayload,
  ReportedIssueResponse,
} from "@/types";

const API_URL = `${String(import.meta.env.VITE_API_URL || "")}/api/`;

function buildRequestSignal(
  callerSignal?: AbortSignal | null,
  timeoutMs = API_TIMEOUT_MS,
): AbortSignal {
  const timeoutSignal = AbortSignal.timeout(timeoutMs);
  return callerSignal
    ? AbortSignal.any([callerSignal, timeoutSignal])
    : timeoutSignal;
}

async function fetchApi<T>(
  endpoint: string,
  options: RequestInit = {},
): Promise<ApiResponse<T>> {
  if (!import.meta.env.VITE_API_URL) {
    const errorMessage =
      "API URL is not configured. Please set VITE_API_URL in your environment file.";
    if (import.meta.env.DEV) {
      console.error(errorMessage);
    }
    return { data: null, error: errorMessage, status: 0 };
  }

  try {
    const response = await fetch(`${API_URL}${endpoint}`, {
      ...options,
      signal: buildRequestSignal(options.signal),
      headers: {
        Accept: "application/json",
        "Content-Type": "application/json",
        ...(options.headers as Record<string, string> | undefined),
      },
    });

    if (!response.ok) {
      let errorText = "";
      try {
        errorText = await response.text();
      } catch {
        errorText = "";
      }
      if (import.meta.env.DEV) {
        console.error(`API Error: ${response.status} - ${errorText}`);
      }
      return {
        data: null,
        error: `Failed to fetch: ${response.statusText}`,
        status: response.status,
      };
    }

    const data = (await response.json()) as T;
    return { data, error: null, status: response.status };
  } catch (error) {
    const isTimeout =
      error instanceof DOMException && error.name === "TimeoutError";
    const errorMessage = isTimeout
      ? "Request timed out. Please try again."
      : error instanceof Error
        ? error.message
        : "A network error occurred.";
    if (import.meta.env.DEV) {
      console.error("Network or parsing error:", errorMessage);
    }
    return { data: null, error: errorMessage, status: 0 };
  }
}

const apiService = {
  trivia: {
    getShuffledCountries: (
      mode?: GameMode,
    ): Promise<ApiResponse<Country[]>> => {
      const modeQuery =
        mode === "capital" || mode === "country" ? `&mode=${mode}` : "";
      return fetchApi<Country[]>(`trivia/?shuffle=true${modeQuery}`);
    },

    checkAnswer: (
      countryId: number,
      userAnswer: string,
      gameMode: GameMode,
      isSkipped = false,
    ): Promise<ApiResponse<AIAnswerResponse>> => {
      return fetchApi<AIAnswerResponse>(`trivia/${countryId}/check-answer/`, {
        method: "POST",
        body: JSON.stringify({
          user_answer: userAnswer,
          game_mode: gameMode,
          is_skipped: isSkipped,
        }),
      });
    },

    getFunFact: (countryId: number): Promise<ApiResponse<{ fact: string }>> => {
      return fetchApi<{ fact: string }>(`trivia/${countryId}/fun-fact/`);
    },
  },

  aiQuiz: {
    generate: (topic: string): Promise<ApiResponse<AIQuestion[]>> => {
      const endpoint = `ai-quiz/generate/?topic=${encodeURIComponent(topic)}`;
      return fetchApi<AIQuestion[]>(endpoint);
    },
    checkAnswer: (
      questionId: number,
      userAnswer: string,
    ): Promise<ApiResponse<AIQuizAnswerResponse>> => {
      return fetchApi<AIQuizAnswerResponse>(
        `ai-quiz/${questionId}/check-answer/`,
        {
          method: "POST",
          body: JSON.stringify({ user_answer: userAnswer }),
        },
      );
    },
  },

  reports: {
    submitIssue: (
      payload: BugReportPayload,
    ): Promise<ApiResponse<ReportedIssueResponse>> => {
      return fetchApi<ReportedIssueResponse>("report-issue/", {
        method: "POST",
        body: JSON.stringify(payload),
      });
    },
  },
};

export default apiService;
