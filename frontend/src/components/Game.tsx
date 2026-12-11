import { useCallback, useEffect, useState } from "react";
import apiService from "@/api/apiService";
import { GameMode, TriviaSessionState } from "@/types";
import { cn } from "@/utils/styleUtils";

import { Button } from "./common/Button";
import { Card, CardContent, CardTitle } from "./common/Card";
import { ReportModal } from "./common/ReportModal";
import ResultDisplay from "./common/ResultDisplay";
import { Section } from "./common/Section";
import { ToolTip } from "./common/ToolTip";

const CARD_BASE_CLASSES =
  "max-w-xl mx-auto shadow-xl bg-bg-light dark:bg-bg-dark text-brand-light dark:text-brand-dark border-2 border-gray-200 dark:border-neutral-800 transition-colors duration-200";

const Game = () => {
  const [session, setSession] = useState<TriviaSessionState | null>(null);
  const [userAnswer, setUserAnswer] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [isBusy, setIsBusy] = useState(false);
  const [busyMessage, setBusyMessage] = useState("Loading...");
  const [error, setError] = useState<string | null>(null);
  const [isReportModalOpen, setIsReportModalOpen] = useState(false);

  const loadSession = useCallback(async (signal?: AbortSignal) => {
    setIsLoading(true);
    setError(null);
    const response = await apiService.session.getState(signal);
    if (signal?.aborted) {
      return;
    }
    if (response.error || !response.data) {
      setError(response.error ?? "Unable to connect to the trivia server.");
    } else {
      setSession(response.data);
    }
    setIsLoading(false);
  }, []);

  useEffect(() => {
    const controller = new AbortController();
    void loadSession(controller.signal);
    return () => controller.abort();
  }, [loadSession]);

  const startMode = async (mode: Exclude<GameMode, null>, topic?: string) => {
    if (isBusy) return;
    setIsBusy(true);
    setBusyMessage(
      mode === "ai-quiz" ? "Loading your quiz..." : "Loading questions...",
    );
    setError(null);
    setUserAnswer("");

    const response = await apiService.session.start(mode, topic);
    if (response.error || !response.data) {
      setError(response.error ?? "Unable to start a new game.");
    } else {
      setSession(response.data);
    }
    setIsBusy(false);
  };

  const submitAnswer = async (answerToSubmit: string, isSkipped = false) => {
    if (isBusy || !session || session.is_answered) return;
    setIsBusy(true);
    setBusyMessage("Grading answer...");
    setError(null);

    const response = await apiService.session.answer(answerToSubmit, isSkipped);
    if (response.error || !response.data) {
      setError(response.error ?? "Error connecting to the grading server.");
    } else {
      setSession(response.data);
    }
    setIsBusy(false);
  };

  const handleNext = async () => {
    if (isBusy || !session) return;
    setIsBusy(true);
    setBusyMessage("Loading next question...");
    setError(null);

    const response = await apiService.session.next();
    if (response.error || !response.data) {
      setError(response.error ?? "Unable to load next question.");
    } else {
      setSession(response.data);
      setUserAnswer("");
    }
    setIsBusy(false);
  };

  const handleReturnToMenu = async () => {
    if (isBusy) return;
    setIsBusy(true);
    setBusyMessage("Returning to menu...");
    setError(null);

    const response = await apiService.session.menu();
    if (response.error || !response.data) {
      setError(response.error ?? "Unable to return to the main menu.");
    } else {
      setSession(response.data);
      setUserAnswer("");
    }
    setIsBusy(false);
  };

  const renderLoadingCard = (message: string) => (
    <Card className={CARD_BASE_CLASSES}>
      <CardContent>
        <div className="flex flex-col justify-center items-center py-12 min-h-75">
          <div className="animate-spin rounded-full h-12 w-12 border-t-2 border-b-2 border-brand-light dark:border-brand-dark mb-4"></div>
          <p className="text-brand-light dark:text-brand-dark font-medium animate-pulse">
            {message}
          </p>
        </div>
      </CardContent>
    </Card>
  );

  const renderErrorBanner = () =>
    error ? (
      <div
        role="alert"
        className="mb-4 p-3 rounded-lg border border-red-300 dark:border-red-800 bg-red-50 dark:bg-red-950/40 text-red-700 dark:text-red-300 text-sm text-center"
      >
        {error}
      </div>
    ) : null;

  const renderModeSelection = (state: TriviaSessionState) => (
    <CardContent>
      <CardTitle as="h2" className="text-center mb-6">
        Choose a Game Mode
      </CardTitle>
      {renderErrorBanner()}
      <div className="flex flex-col space-y-4">
        <Button
          size="lg"
          fullWidth
          disabled={isBusy}
          onClick={() => void startMode("capital")}
        >
          <span>Guess the Capital </span>
          <div className="text-xs font-normal opacity-60 ml-2">
            (High Score: {state.high_scores.capital})
          </div>
        </Button>
        <Button
          size="lg"
          fullWidth
          disabled={isBusy}
          onClick={() => void startMode("country")}
        >
          <span>Guess the Country </span>
          <div className="text-xs font-normal opacity-60 ml-2">
            (High Score: {state.high_scores.country})
          </div>
        </Button>
        <CardTitle
          as="h3"
          className="text-center pt-4 border-t border-gray-200 dark:border-neutral-800 flex items-center justify-center gap-2 mt-2"
        >
          AI-Generated Quizzes
          <ToolTip
            text={`Trivia is based on historical data available up to ${state.knowledge_cutoff}.`}
          />
        </CardTitle>
        {state.available_topics.map(({ topic, label }) => (
          <Button
            key={topic}
            size="lg"
            variant="outline"
            fullWidth
            disabled={isBusy}
            onClick={() => void startMode("ai-quiz", topic)}
          >
            {label}
          </Button>
        ))}
      </div>
    </CardContent>
  );

  const renderGameOver = (state: TriviaSessionState) => (
    <CardContent>
      <CardTitle as="h2" className="text-center mb-4">
        Game Over!
      </CardTitle>
      {renderErrorBanner()}
      <div className="text-center mb-6">
        <p className="text-2xl mb-2 text-brand-light dark:text-brand-dark">
          Your final score is: {state.score} / {state.total_count}
        </p>
        <p className="text-sm opacity-70 mb-2 text-brand-light dark:text-brand-dark">
          Accuracy: {state.accuracy_percentage}%
        </p>
        {(state.game_mode === "capital" || state.game_mode === "country") && (
          <p className="text-lg opacity-60 text-brand-light dark:text-brand-dark">
            High Score: {state.high_scores[state.game_mode]}
          </p>
        )}
      </div>
      <div className="flex flex-col space-y-4">
        <Button
          size="lg"
          fullWidth
          disabled={isBusy}
          onClick={() => {
            if (state.game_mode) {
              void startMode(state.game_mode, state.topic ?? undefined);
            }
          }}
        >
          Play Again
        </Button>
        <Button
          variant="secondary"
          fullWidth
          disabled={isBusy}
          onClick={() => void handleReturnToMenu()}
        >
          Back to Menu
        </Button>
      </div>
    </CardContent>
  );

  const renderActiveQuestion = (state: TriviaSessionState) => {
    const question = state.current_question;
    if (!question) {
      return renderGameOver(state);
    }

    const isMultipleChoice = question.input_type === "multiple_choice";

    return (
      <CardContent>
        <div className="flex justify-center mb-4">
          <Button
            variant="outline"
            size="sm"
            disabled={isBusy}
            onClick={() => void handleReturnToMenu()}
          >
            Back to Main Menu
          </Button>
        </div>
        {renderErrorBanner()}
        <div className="flex justify-between items-center mb-4 text-sm opacity-60 text-brand-light dark:text-brand-dark">
          <span className="font-semibold">Score: {state.score}</span>
          <span>
            Question: {state.current_question_number} / {state.total_count}
          </span>
        </div>
        <CardTitle as="h3" className="text-center mb-6 text-xl">
          {question.prompt}
        </CardTitle>
        <form
          onSubmit={(e) => {
            e.preventDefault();
            if (!state.is_answered && !isBusy && userAnswer.trim()) {
              void submitAnswer(userAnswer);
            }
          }}
        >
          {isMultipleChoice ? (
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 mb-4">
              {question.options.map((option) => (
                <Button
                  key={option}
                  type="button"
                  variant="outline"
                  fullWidth
                  disabled={state.is_answered || isBusy}
                  onClick={() => void submitAnswer(option)}
                >
                  {option}
                </Button>
              ))}
            </div>
          ) : (
            <>
              <input
                type="text"
                value={userAnswer}
                onChange={(e) => setUserAnswer(e.target.value)}
                disabled={state.is_answered || isBusy}
                className={cn(
                  "w-full p-3 border rounded-lg bg-bg-light dark:bg-bg-dark text-brand-light dark:text-brand-dark border-gray-300 dark:border-neutral-700 focus:outline-none focus:border-brand-light dark:focus:border-brand-dark focus:ring-1 focus:ring-brand-light dark:focus:ring-brand-dark transition-colors",
                )}
                placeholder="Type your answer..."
                autoFocus
              />
              {!state.is_answered && (
                <div className="mt-4 flex flex-col sm:flex-row gap-2">
                  <Button
                    type="button"
                    fullWidth
                    variant="secondary"
                    disabled={isBusy}
                    onClick={() => void submitAnswer("", true)}
                  >
                    I don't know!🤷🏽
                  </Button>
                  <Button type="submit" size="lg" fullWidth disabled={isBusy}>
                    {isBusy ? "Grading..." : "Submit"}
                  </Button>
                </div>
              )}
            </>
          )}
        </form>
        {state.is_answered && (
          <Button
            type="button"
            size="lg"
            fullWidth
            disabled={isBusy}
            className="mt-4 animate-fade-in"
            onClick={() => void handleNext()}
          >
            Next Question
          </Button>
        )}
        {state.last_result && (
          <ResultDisplay
            type={state.last_result.type}
            message={state.last_result.message}
          />
        )}
        {state.last_result?.fun_fact && (
          <div className="mt-4 p-3 bg-gray-50 dark:bg-neutral-900 rounded-lg text-sm text-center italic border border-gray-200 dark:border-neutral-800 text-brand-light dark:text-brand-dark animate-fade-in-up">
            {state.last_result.fun_fact}
          </div>
        )}
        {isBusy && !state.is_answered && (
          <div className="mt-4 text-center text-sm opacity-70 animate-pulse">
            {busyMessage}
          </div>
        )}
        <div className="mt-4 text-center">
          <button
            type="button"
            onClick={() => setIsReportModalOpen(true)}
            className="text-xs text-brand-light dark:text-brand-dark opacity-50 hover:opacity-100 underline transition-opacity duration-200"
          >
            Report an issue with this question
          </button>
        </div>
      </CardContent>
    );
  };

  if (isLoading) {
    return <Section id="game">{renderLoadingCard("Loading trivia...")}</Section>;
  }

  if (!session) {
    return (
      <Section id="game">
        <Card className={CARD_BASE_CLASSES}>
          <CardContent>
            <div className="flex flex-col justify-center items-center py-12 min-h-75 text-center">
              <div className="text-red-500 mb-4 text-5xl">⚠️</div>
              <CardTitle as="h3" className="mb-2 text-xl font-bold">
                Trivia Server Unavailable
              </CardTitle>
              <p className="opacity-70 mb-6 text-brand-light dark:text-brand-dark">
                {error ?? "Could not load your session. Please try again."}
              </p>
              <Button variant="secondary" onClick={() => void loadSession()}>
                Retry
              </Button>
            </div>
          </CardContent>
        </Card>
      </Section>
    );
  }

  return (
    <Section id="game">
      {isBusy && session.status_state === "menu" ? (
        renderLoadingCard(busyMessage)
      ) : (
        <Card className={CARD_BASE_CLASSES}>
          {session.status_state === "menu"
            ? renderModeSelection(session)
            : session.status_state === "game_over"
              ? renderGameOver(session)
              : renderActiveQuestion(session)}
        </Card>
      )}
      <ReportModal
        isOpen={isReportModalOpen}
        onClose={() => setIsReportModalOpen(false)}
        countryName={session.current_question?.report_country_name ?? undefined}
        questionId={session.current_question?.report_question_id ?? undefined}
      />
    </Section>
  );
};

export default Game;
