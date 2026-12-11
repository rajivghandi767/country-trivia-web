export interface ApiResponse<T> {
  data: T | null;
  error: string | null;
  status: number;
}

export type GameMode = "capital" | "country" | "ai-quiz" | null;
export type SessionStatus = "menu" | "playing" | "game_over";
export type ResultType = "correct" | "incorrect" | null;
export type QuestionInputType = "text" | "multiple_choice";

export interface TopicOption {
  topic: string;
  label: string;
}

export interface CurrentQuestion {
  prompt: string;
  input_type: QuestionInputType;
  options: string[];
  report_country_name: string | null;
  report_question_id: number | null;
}

export interface TurnResult {
  type: ResultType;
  message: string;
  fun_fact: string | null;
  country_name: string | null;
}

export interface HighScores {
  capital: number;
  country: number;
}

export interface TriviaSessionState {
  status_state: SessionStatus;
  game_mode: GameMode;
  topic: string | null;
  score: number;
  current_question_number: number;
  total_count: number;
  answered_count: number;
  accuracy_percentage: number;
  is_answered: boolean;
  is_game_over: boolean;
  current_question: CurrentQuestion | null;
  last_result: TurnResult | null;
  high_scores: HighScores;
  available_topics: TopicOption[];
  knowledge_cutoff: string;
  csrf_token?: string;
}

export interface BugReportPayload {
  issue_type: "fact_error" | "typo" | "ui_bug" | "other";
  user_note: string;
  country_name?: string;
  question_id?: number;
}

export interface ReportedIssueResponse {
  id: number;
  issue_type: BugReportPayload["issue_type"];
  user_note: string;
  country_name?: string | null;
  question_id?: number | null;
  resolved: boolean;
  created_at: string;
}
