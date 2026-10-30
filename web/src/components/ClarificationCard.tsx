import { HelpCircle, Send, Sparkles } from "lucide-react";
import { useState } from "react";
import type {
  ChatApprovalDecision,
  ClarificationPayload,
  ClarificationQuestion,
} from "../lib/api";
import { cn } from "../lib/utils";
import { Button } from "./ui/Button";
import { Spinner } from "./ui/Spinner";

interface ClarificationCardProps {
  clarification: ClarificationPayload;
  onSubmit: (decisions: ChatApprovalDecision[]) => void;
  busy?: boolean;
}

export function ClarificationCard({
  clarification,
  onSubmit,
  busy = false,
}: ClarificationCardProps) {
  const questions = clarification.questions || [];

  // Initialize form state from defaults
  const [answers, setAnswers] = useState<Record<string, unknown>>(() => {
    const initial: Record<string, unknown> = {};
    for (const q of questions) {
      if (q.default !== undefined && q.default !== null) {
        initial[q.id] = q.default;
      } else if (q.type === "multi_select") {
        initial[q.id] = [];
      } else if (q.type === "single_select" && q.options && q.options.length > 0) {
        // Sensible initial pick if required
        if (q.required) {
          initial[q.id] = q.options[0].value;
        }
      }
    }
    return initial;
  });

  const [errors, setErrors] = useState<Record<string, string>>({});

  function handleSingleSelect(qId: string, val: string) {
    setAnswers((prev) => ({ ...prev, [qId]: val }));
    setErrors((prev) => {
      const next = { ...prev };
      delete next[qId];
      return next;
    });
  }

  function handleMultiSelect(qId: string, val: string) {
    setAnswers((prev) => {
      const current = Array.isArray(prev[qId]) ? (prev[qId] as string[]) : [];
      const updated = current.includes(val)
        ? current.filter((item) => item !== val)
        : [...current, val];
      return { ...prev, [qId]: updated };
    });
    setErrors((prev) => {
      const next = { ...prev };
      delete next[qId];
      return next;
    });
  }

  function handleTextChange(qId: string, val: string) {
    setAnswers((prev) => ({ ...prev, [qId]: val }));
    setErrors((prev) => {
      const next = { ...prev };
      delete next[qId];
      return next;
    });
  }

  function handleSubmit() {
    const newErrors: Record<string, string> = {};

    for (const q of questions) {
      const val = answers[q.id];
      const isEmpty =
        val === undefined ||
        val === null ||
        val === "" ||
        (Array.isArray(val) && val.length === 0);

      if (q.required && isEmpty) {
        newErrors[q.id] = "This question is required.";
      }

      if (q.type === "numeric" && val !== undefined && val !== "") {
        const num = Number(val);
        if (Number.isNaN(num)) {
          newErrors[q.id] = "Please enter a valid number.";
        } else if (q.min_value !== undefined && num < q.min_value) {
          newErrors[q.id] = `Minimum value is ${q.min_value}.`;
        } else if (q.max_value !== undefined && num > q.max_value) {
          newErrors[q.id] = `Maximum value is ${q.max_value}.`;
        }
      }
    }

    if (Object.keys(newErrors).length > 0) {
      setErrors(newErrors);
      return;
    }

    // Submit answers as a respond decision
    onSubmit([
      {
        type: "respond",
        answers,
        message: JSON.stringify(answers),
      },
    ]);
  }

  if (!questions.length) return null;

  return (
    <div className="mt-3 rounded-2xl border border-accent/25 bg-surface-1 p-4 shadow-sm">
      {/* Header */}
      <div className="flex items-start gap-2.5">
        <div className="flex h-7 w-7 shrink-0 items-center justify-center rounded-xl bg-accent/10 text-accent">
          <Sparkles className="h-4 w-4" />
        </div>
        <div className="min-w-0 flex-1">
          <h4 className="text-xs font-semibold text-ink-1">
            {clarification.title || "Clarify your requirements"}
          </h4>
          {clarification.description ? (
            <p className="mt-0.5 text-xs text-ink-3 leading-relaxed">
              {clarification.description}
            </p>
          ) : null}
        </div>
      </div>

      {/* Questions Form */}
      <div className="mt-4 space-y-4">
        {questions.map((q) => (
          <div key={q.id} className="space-y-1.5">
            <div className="flex items-center justify-between text-xs">
              <label className="font-medium text-ink-1 flex items-center gap-1">
                {q.label}
                {q.required ? (
                  <span className="text-danger font-semibold">*</span>
                ) : (
                  <span className="text-[10px] text-ink-3 font-normal">
                    (optional)
                  </span>
                )}
              </label>
              {q.help_text ? (
                <span
                  title={q.help_text}
                  className="text-ink-3 hover:text-ink-2 cursor-help"
                >
                  <HelpCircle className="h-3 w-3" />
                </span>
              ) : null}
            </div>

            {/* Render input depending on question type */}
            {renderQuestionInput(
              q,
              answers[q.id],
              handleSingleSelect,
              handleMultiSelect,
              handleTextChange,
              busy,
            )}

            {/* Error Message */}
            {errors[q.id] ? (
              <p className="text-[11px] text-danger font-medium mt-1">
                {errors[q.id]}
              </p>
            ) : null}
          </div>
        ))}
      </div>

      {/* Continue Action Button */}
      <div className="mt-4 flex items-center justify-end border-t border-border/40 pt-3">
        <Button
          size="sm"
          onClick={handleSubmit}
          disabled={busy}
          className="gap-1.5"
        >
          {busy ? <Spinner /> : <Send className="h-3.5 w-3.5" />}
          Continue
        </Button>
      </div>
    </div>
  );
}

function renderQuestionInput(
  q: ClarificationQuestion,
  value: unknown,
  onSingleSelect: (id: string, val: string) => void,
  onMultiSelect: (id: string, val: string) => void,
  onTextChange: (id: string, val: string) => void,
  disabled: boolean,
) {
  const options = q.options || [];

  switch (q.type) {
    case "single_select":
      return (
        <div className="grid gap-1.5 sm:grid-cols-2">
          {options.map((opt) => {
            const isSelected = value === opt.value;
            return (
              <button
                key={opt.value}
                type="button"
                disabled={disabled}
                onClick={() => onSingleSelect(q.id, opt.value)}
                className={cn(
                  "flex items-start gap-2.5 rounded-xl border p-2.5 text-left text-xs transition-colors",
                  isSelected
                    ? "border-accent bg-accent/5 font-medium text-ink-1"
                    : "border-border/60 bg-surface-2/40 text-ink-2 hover:border-border hover:bg-surface-2",
                  disabled && "opacity-50 cursor-not-allowed",
                )}
              >
                <div
                  className={cn(
                    "mt-0.5 h-3.5 w-3.5 shrink-0 rounded-full border flex items-center justify-center transition-colors",
                    isSelected
                      ? "border-accent bg-accent text-paper"
                      : "border-border-strong/70 bg-paper",
                  )}
                >
                  {isSelected ? (
                    <div className="h-1.5 w-1.5 rounded-full bg-paper" />
                  ) : null}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="font-medium text-ink-1">{opt.label}</div>
                  {opt.description ? (
                    <div className="mt-0.5 text-[11px] text-ink-3">
                      {opt.description}
                    </div>
                  ) : null}
                </div>
              </button>
            );
          })}
        </div>
      );

    case "multi_select": {
      const selectedList = Array.isArray(value) ? (value as string[]) : [];
      return (
        <div className="grid gap-1.5 sm:grid-cols-2">
          {options.map((opt) => {
            const isChecked = selectedList.includes(opt.value);
            return (
              <button
                key={opt.value}
                type="button"
                disabled={disabled}
                onClick={() => onMultiSelect(q.id, opt.value)}
                className={cn(
                  "flex items-start gap-2.5 rounded-xl border p-2.5 text-left text-xs transition-colors",
                  isChecked
                    ? "border-accent bg-accent/5 font-medium text-ink-1"
                    : "border-border/60 bg-surface-2/40 text-ink-2 hover:border-border hover:bg-surface-2",
                  disabled && "opacity-50 cursor-not-allowed",
                )}
              >
                <div
                  className={cn(
                    "mt-0.5 h-3.5 w-3.5 shrink-0 rounded border flex items-center justify-center transition-colors",
                    isChecked
                      ? "border-accent bg-accent text-paper"
                      : "border-border-strong/70 bg-paper",
                  )}
                >
                  {isChecked ? (
                    <svg
                      className="h-2.5 w-2.5 fill-current"
                      viewBox="0 0 20 20"
                    >
                      <path
                        fillRule="evenodd"
                        d="M16.707 5.293a1 1 0 010 1.414l-8 8a1 1 0 01-1.414 0l-4-4a1 1 0 011.414-1.414L8 12.586l7.293-7.293a1 1 0 011.414 0z"
                        clipRule="evenodd"
                      />
                    </svg>
                  ) : null}
                </div>
                <div className="min-w-0 flex-1">
                  <div className="font-medium text-ink-1">{opt.label}</div>
                  {opt.description ? (
                    <div className="mt-0.5 text-[11px] text-ink-3">
                      {opt.description}
                    </div>
                  ) : null}
                </div>
              </button>
            );
          })}
        </div>
      );
    }

    case "dropdown":
      return (
        <select
          disabled={disabled}
          value={String(value || "")}
          onChange={(e) => onSingleSelect(q.id, e.target.value)}
          className="w-full rounded-xl border border-border bg-surface-1 px-3 py-2 text-xs text-ink-1 focus:border-accent focus:outline-none"
        >
          <option value="">Select an option...</option>
          {options.map((opt) => (
            <option key={opt.value} value={opt.value}>
              {opt.label}
            </option>
          ))}
        </select>
      );

    case "long_text":
      return (
        <textarea
          rows={3}
          disabled={disabled}
          value={String(value || "")}
          placeholder={q.placeholder || "Enter details..."}
          onChange={(e) => onTextChange(q.id, e.target.value)}
          className="w-full rounded-xl border border-border bg-surface-1 px-3 py-2 text-xs text-ink-1 placeholder:text-ink-3 focus:border-accent focus:outline-none"
        />
      );

    case "numeric":
      return (
        <input
          type="number"
          disabled={disabled}
          min={q.min_value}
          max={q.max_value}
          value={value !== undefined ? String(value) : ""}
          placeholder={q.placeholder || "Number..."}
          onChange={(e) => onTextChange(q.id, e.target.value)}
          className="w-full rounded-xl border border-border bg-surface-1 px-3 py-2 text-xs text-ink-1 placeholder:text-ink-3 focus:border-accent focus:outline-none"
        />
      );

    case "date":
      return (
        <input
          type="date"
          disabled={disabled}
          value={String(value || "")}
          onChange={(e) => onTextChange(q.id, e.target.value)}
          className="w-full rounded-xl border border-border bg-surface-1 px-3 py-2 text-xs text-ink-1 focus:border-accent focus:outline-none"
        />
      );

    case "short_text":
    default:
      return (
        <input
          type="text"
          disabled={disabled}
          value={String(value || "")}
          placeholder={q.placeholder || "Enter answer..."}
          onChange={(e) => onTextChange(q.id, e.target.value)}
          className="w-full rounded-xl border border-border bg-surface-1 px-3 py-2 text-xs text-ink-1 placeholder:text-ink-3 focus:border-accent focus:outline-none"
        />
      );
  }
}
