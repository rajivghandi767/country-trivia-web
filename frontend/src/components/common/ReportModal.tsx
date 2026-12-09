import { useState, useRef, useEffect, useId } from "react";
import apiService from "@/api/apiService";
import {
  MAX_REPORT_NOTE_LENGTH,
  REPORT_SUCCESS_CLOSE_MS,
} from "@/constants";
import { BugReportPayload } from "@/types";
import { Button } from "./Button";

interface ReportModalProps {
  isOpen: boolean;
  onClose: () => void;
  countryName?: string;
  questionId?: number;
}

function isPointerOutsideDialog(
  e: PointerEvent,
  dialog: HTMLDialogElement,
): boolean {
  const rect = dialog.getBoundingClientRect();
  return (
    e.clientX < rect.left ||
    e.clientX > rect.right ||
    e.clientY < rect.top ||
    e.clientY > rect.bottom
  );
}

export const ReportModal: React.FC<ReportModalProps> = ({
  isOpen,
  onClose,
  countryName,
  questionId,
}) => {
  const [issueType, setIssueType] =
    useState<BugReportPayload["issue_type"]>("fact_error");
  const [userNote, setUserNote] = useState("");
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [success, setSuccess] = useState(false);
  const [submitError, setSubmitError] = useState<string | null>(null);
  const timeoutRef = useRef<ReturnType<typeof setTimeout> | null>(null);
  const dialogRef = useRef<HTMLDialogElement>(null);
  const onCloseRef = useRef(onClose);
  const titleId = useId();
  const issueTypeId = useId();
  const detailsId = useId();

  useEffect(() => {
    onCloseRef.current = onClose;
  }, [onClose]);

  useEffect(() => {
    return () => {
      if (timeoutRef.current) clearTimeout(timeoutRef.current);
    };
  }, []);

  useEffect(() => {
    const dialog = dialogRef.current;
    if (!dialog) return;

    if (isOpen) {
      setSubmitError(null);
      if (!dialog.open) {
        if (typeof dialog.showModal === "function") {
          dialog.showModal();
        } else {
          dialog.setAttribute("open", "");
        }
      }
    } else if (dialog.open) {
      if (typeof dialog.close === "function") {
        dialog.close();
      } else {
        dialog.removeAttribute("open");
      }
    }
  }, [isOpen]);

  useEffect(() => {
    if (!isOpen) return;
    const dialog = dialogRef.current;
    if (!dialog) return;

    const handleClose = () => {
      dialog.returnValue = "";
      onCloseRef.current();
    };
    dialog.addEventListener("close", handleClose);

    const supportsClosedBy =
      typeof HTMLDialogElement !== "undefined" &&
      "closedBy" in HTMLDialogElement.prototype;

    if (supportsClosedBy) {
      return () => {
        dialog.removeEventListener("close", handleClose);
      };
    }

    let pressedOutside = false;
    const handlePointerDown = (e: PointerEvent) => {
      pressedOutside = isPointerOutsideDialog(e, dialog);
    };
    const handlePointerUp = (e: PointerEvent) => {
      if (pressedOutside && isPointerOutsideDialog(e, dialog) && dialog.open) {
        dialog.close();
      }
      pressedOutside = false;
    };

    dialog.addEventListener("pointerdown", handlePointerDown);
    dialog.addEventListener("pointerup", handlePointerUp);
    return () => {
      dialog.removeEventListener("close", handleClose);
      dialog.removeEventListener("pointerdown", handlePointerDown);
      dialog.removeEventListener("pointerup", handlePointerUp);
    };
  }, [isOpen]);

  if (!isOpen) return null;

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSubmitting(true);
    setSubmitError(null);

    const result = await apiService.reports.submitIssue({
      issue_type: issueType,
      user_note: userNote,
      country_name: countryName,
      question_id: questionId,
    });

    setIsSubmitting(false);

    if (!result.error) {
      setSuccess(true);
      timeoutRef.current = setTimeout(() => {
        onClose();
        setSuccess(false);
        setUserNote("");
      }, REPORT_SUCCESS_CLOSE_MS);
    } else {
      setSubmitError("Failed to send report. Please try again later.");
    }
  };

  const closedByAttr = { closedby: "any" } as Record<string, string>;

  return (
    <dialog
      ref={dialogRef}
      {...closedByAttr}
      aria-labelledby={titleId}
      className="m-auto w-[calc(100%-2rem)] max-w-md bg-bg-light dark:bg-bg-dark text-brand-light dark:text-brand-dark border border-gray-200 dark:border-neutral-800 rounded-xl p-6 shadow-2xl relative transition-colors duration-200 backdrop:bg-black/60 backdrop:backdrop-blur-sm"
    >
      <button
        type="button"
        onClick={onClose}
        className="absolute top-4 right-4 opacity-50 hover:opacity-100 transition-opacity"
        aria-label="Close modal"
      >
        ✕
      </button>

      <h1 id={titleId} className="text-xl font-bold mb-4">
        Report an Issue
      </h1>

      {success ? (
        <div
          role="status"
          aria-live="polite"
          className="text-emerald-600 dark:text-emerald-400 font-medium text-center py-6 animate-fade-in"
        >
          Thanks for the heads up! We'll look into it.
        </div>
      ) : (
        <form
          onSubmit={(e) => {
            void handleSubmit(e);
          }}
          className="space-y-4 animate-fade-in"
        >
          {submitError && (
            <div
              role="alert"
              className="rounded-md border border-red-300 dark:border-red-800 bg-red-50 dark:bg-red-950/40 px-3 py-2 text-sm text-red-700 dark:text-red-300"
            >
              {submitError}
            </div>
          )}

          <div>
            <label
              htmlFor={issueTypeId}
              className="block text-sm font-medium mb-1 opacity-80"
            >
              What's wrong?
            </label>
            <select
              id={issueTypeId}
              name="issue_type"
              value={issueType}
              onChange={(e) =>
                setIssueType(e.target.value as BugReportPayload["issue_type"])
              }
              className="w-full rounded-md border border-gray-300 dark:border-neutral-700 bg-bg-light dark:bg-bg-dark text-brand-light dark:text-brand-dark p-2.5 focus:outline-none focus:border-brand-light dark:focus:border-brand-dark focus:ring-1 focus:ring-brand-light dark:focus:ring-brand-dark transition-colors"
            >
              <option value="fact_error">The fact or answer is wrong</option>
              <option value="typo">Typo or grammar mistake</option>
              <option value="ui_bug">Something looks broken</option>
              <option value="other">Other</option>
            </select>
          </div>

          <div>
            <label
              htmlFor={detailsId}
              className="block text-sm font-medium mb-1 opacity-80"
            >
              Details
            </label>
            <textarea
              id={detailsId}
              name="user_note"
              required
              maxLength={MAX_REPORT_NOTE_LENGTH}
              rows={3}
              placeholder="What should it say instead?"
              value={userNote}
              onChange={(e) => setUserNote(e.target.value)}
              className="w-full rounded-md border border-gray-300 dark:border-neutral-700 bg-bg-light dark:bg-bg-dark text-brand-light dark:text-brand-dark p-2.5 focus:outline-none focus:border-brand-light dark:focus:border-brand-dark focus:ring-1 focus:ring-brand-light dark:focus:ring-brand-dark transition-colors"
            />
          </div>

          <div className="flex justify-end gap-3 pt-4">
            <Button type="button" variant="outline" onClick={onClose}>
              Cancel
            </Button>
            <Button type="submit" disabled={isSubmitting}>
              {isSubmitting ? "Sending..." : "Submit Report"}
            </Button>
          </div>
        </form>
      )}
    </dialog>
  );
};
