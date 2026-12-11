import { API_TIMEOUT_MS } from "@/constants";
import {
  ApiResponse,
  BugReportPayload,
  GameMode,
  ReportedIssueResponse,
  TriviaSessionState,
} from "@/types";

const API_URL = `${String(import.meta.env.VITE_API_URL || "")}/api/`;
const STATE_CHANGING_METHODS = new Set(["POST", "PUT", "PATCH", "DELETE"]);

let cachedCsrfToken = "";

function getCookie(name: string): string {
  if (typeof document === "undefined" || !document.cookie) {
    return "";
  }
  const prefix = `${name}=`;
  for (const rawCookie of document.cookie.split(";")) {
    const cookie = rawCookie.trim();
    if (cookie.startsWith(prefix)) {
      return decodeURIComponent(cookie.slice(prefix.length));
    }
  }
  return "";
}

function buildRequestSignal(
  callerSignal?: AbortSignal | null,
  timeoutMs = API_TIMEOUT_MS,
): AbortSignal {
  const timeoutSignal = AbortSignal.timeout(timeoutMs);
  return callerSignal
    ? AbortSignal.any([callerSignal, timeoutSignal])
    : timeoutSignal;
}

function captureCsrfToken(data: unknown): void {
  if (
    typeof data === "object" &&
    data !== null &&
    "csrf_token" in data &&
    typeof data.csrf_token === "string" &&
    data.csrf_token
  ) {
    cachedCsrfToken = data.csrf_token;
  }
}

export function resetCsrfTokenCache(): void {
  cachedCsrfToken = "";
}

async function fetchApi<T>(
  endpoint: string,
  options: RequestInit = {},
): Promise<ApiResponse<T>> {
  if (!import.meta.env.VITE_API_URL) {
    return {
      data: null,
      error: "API URL is not configured.",
      status: 0,
    };
  }

  const method = (options.method ?? "GET").toUpperCase();
  const headers: Record<string, string> = {
    Accept: "application/json",
    "Content-Type": "application/json",
    ...(options.headers as Record<string, string> | undefined),
  };

  if (STATE_CHANGING_METHODS.has(method)) {
    const csrfToken = cachedCsrfToken || getCookie("csrftoken");
    if (csrfToken) {
      headers["X-CSRFToken"] = csrfToken;
    }
  }

  try {
    const response = await fetch(`${API_URL}${endpoint}`, {
      ...options,
      credentials: "include",
      signal: buildRequestSignal(options.signal),
      headers,
    });

    if (!response.ok) {
      let errorMessage = `Request failed (${response.status})`;
      try {
        const errorBody: unknown = await response.json();
        if (
          typeof errorBody === "object" &&
          errorBody !== null &&
          "error" in errorBody &&
          typeof errorBody.error === "string" &&
          errorBody.error
        ) {
          errorMessage = errorBody.error;
        }
      } catch {
        // Non-JSON error body; keep status fallback message.
      }
      return {
        data: null,
        error: errorMessage,
        status: response.status,
      };
    }

    const data = (await response.json()) as T;
    captureCsrfToken(data);
    return { data, error: null, status: response.status };
  } catch (error) {
    const isTimeout =
      error instanceof DOMException && error.name === "TimeoutError";
    const errorMessage = isTimeout
      ? "Request timed out. Please try again."
      : error instanceof Error
        ? error.message
        : "A network error occurred.";
    return { data: null, error: errorMessage, status: 0 };
  }
}

const apiService = {
  session: {
    getState: (
      signal?: AbortSignal,
    ): Promise<ApiResponse<TriviaSessionState>> => {
      return fetchApi<TriviaSessionState>("session/", { signal });
    },

    start: (
      mode: Exclude<GameMode, null>,
      topic?: string,
    ): Promise<ApiResponse<TriviaSessionState>> => {
      return fetchApi<TriviaSessionState>("session/start/", {
        method: "POST",
        body: JSON.stringify(topic ? { mode, topic } : { mode }),
      });
    },

    answer: (
      userAnswer: string,
      isSkipped = false,
    ): Promise<ApiResponse<TriviaSessionState>> => {
      return fetchApi<TriviaSessionState>("session/answer/", {
        method: "POST",
        body: JSON.stringify({
          user_answer: userAnswer,
          is_skipped: isSkipped,
        }),
      });
    },

    next: (): Promise<ApiResponse<TriviaSessionState>> => {
      return fetchApi<TriviaSessionState>("session/next/", {
        method: "POST",
        body: JSON.stringify({}),
      });
    },

    menu: (): Promise<ApiResponse<TriviaSessionState>> => {
      return fetchApi<TriviaSessionState>("session/menu/", {
        method: "POST",
        body: JSON.stringify({}),
      });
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
