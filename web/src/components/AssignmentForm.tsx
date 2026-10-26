import { useState, type FormEvent } from "react";
import type {
  Assignment,
  AssignmentPayload,
  AssignmentPriority,
  AssignmentStatus,
  Course,
} from "../lib/api";
import { defaultDueLocal, toLocalInput, toUtcIso } from "../lib/time";
import { Button } from "./ui/Button";
import { Field, Input, Select, Textarea } from "./ui/Input";
import { Spinner } from "./ui/Spinner";

const STATUS_OPTIONS: Array<{ value: AssignmentStatus; label: string }> = [
  { value: "todo", label: "To do" },
  { value: "doing", label: "In progress" },
  { value: "done", label: "Done" },
];

const PRIORITY_OPTIONS: Array<{
  value: AssignmentPriority;
  label: string;
}> = [
  { value: "low", label: "Low" },
  { value: "med", label: "Medium" },
  { value: "high", label: "High" },
];

export function AssignmentForm({
  courses,
  timezone,
  initial,
  defaultCourseId,
  onSubmit,
  onCancel,
  submitting = false,
  submitLabel,
}: {
  courses: Course[];
  timezone: string;
  initial?: Assignment;
  defaultCourseId?: string;
  onSubmit: (payload: AssignmentPayload, files?: File[]) => void;
  onCancel?: () => void;
  submitting?: boolean;
  submitLabel?: string;
}) {
  const [title, setTitle] = useState(initial?.title ?? "");
  const [courseId, setCourseId] = useState(
    initial?.course_id ?? defaultCourseId ?? courses[0]?.id ?? "",
  );
  const [dueLocal, setDueLocal] = useState(
    initial ? toLocalInput(initial.due_at, initial.timezone) : defaultDueLocal(timezone),
  );
  const [priority, setPriority] = useState<AssignmentPriority>(
    initial?.priority ?? "med",
  );
  const [status, setStatus] = useState<AssignmentStatus>(
    initial?.status ?? "todo",
  );
  const [description, setDescription] = useState(initial?.description ?? "");
  const [checklistText, setChecklistText] = useState("");
  const [briefFiles, setBriefFiles] = useState<File[]>([]);
  const [error, setError] = useState("");

  if (courses.length === 0) {
    return (
      <p className="rounded-lg bg-warn-soft px-3 py-2 text-sm text-warn">
        Create a course first, then add an assignment to it.
      </p>
    );
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!title.trim()) {
      setError("Give the assignment a title.");
      return;
    }
    if (!courseId) {
      setError("Choose a course.");
      return;
    }
    if (!dueLocal) {
      setError("Choose a due date and time.");
      return;
    }

    let dueAt: string;
    try {
      dueAt = toUtcIso(dueLocal, timezone);
    } catch {
      setError("That due date is not valid.");
      return;
    }

    setError("");
    const checklist = checklistText
      .split("\n")
      .map((item) => item.trim())
      .filter(Boolean);

    const payload: AssignmentPayload = {
      course_id: courseId,
      title: title.trim(),
      description: description.trim() || undefined,
      due_at: dueAt,
      timezone,
      status,
      priority,
    };
    if (!initial && checklist.length > 0) {
      payload.checklist = checklist;
    }
    onSubmit(payload, briefFiles);
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <Field label="Title" htmlFor="assignment-title">
        <Input
          id="assignment-title"
          value={title}
          onChange={(event) => setTitle(event.target.value)}
          placeholder="Problem set 3"
          maxLength={160}
          required
        />
      </Field>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Course" htmlFor="assignment-course">
          <Select
            id="assignment-course"
            value={courseId}
            onChange={(event) => setCourseId(event.target.value)}
          >
            {courses.map((course) => (
              <option key={course.id} value={course.id}>
                {course.name}
              </option>
            ))}
          </Select>
        </Field>
        <Field
          label="Due"
          htmlFor="assignment-due"
          hint={`In ${timezone}`}
        >
          <Input
            id="assignment-due"
            type="datetime-local"
            value={dueLocal}
            onChange={(event) => setDueLocal(event.target.value)}
            required
          />
        </Field>
      </div>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Priority" htmlFor="assignment-priority">
          <Select
            id="assignment-priority"
            value={priority}
            onChange={(event) =>
              setPriority(event.target.value as AssignmentPriority)
            }
          >
            {PRIORITY_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
        </Field>
        <Field label="Status" htmlFor="assignment-status">
          <Select
            id="assignment-status"
            value={status}
            onChange={(event) =>
              setStatus(event.target.value as AssignmentStatus)
            }
          >
            {STATUS_OPTIONS.map((option) => (
              <option key={option.value} value={option.value}>
                {option.label}
              </option>
            ))}
          </Select>
        </Field>
      </div>

      <Field
        label="Description"
        htmlFor="assignment-description"
        hint="Optional. Paste the brief or add your own notes."
      >
        <Textarea
          id="assignment-description"
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          rows={4}
          maxLength={20_000}
          placeholder="What needs to be done?"
        />
      </Field>

      {!initial ? <Field label="Instructor files" htmlFor="assignment-files" hint="Upload the assignment brief, rubric, or starter files.">
        <Input id="assignment-files" type="file" multiple accept=".pdf,.docx,.pptx,.txt,.md,.csv,.py,.js,.ts,.sql,.ipynb" onChange={(event) => setBriefFiles(Array.from(event.target.files ?? []).slice(0, 12))} />
      </Field> : null}

      {!initial ? (
        <Field
          label="Checklist"
          htmlFor="assignment-checklist"
          hint="One item per line. You can edit these later."
        >
          <Textarea
            id="assignment-checklist"
            value={checklistText}
            onChange={(event) => setChecklistText(event.target.value)}
            rows={3}
            placeholder={"Read the chapter\nDraft the answers\nSubmit"}
          />
        </Field>
      ) : null}

      {error ? <p className="text-sm text-danger">{error}</p> : null}

      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={submitting}>
          {submitting ? <Spinner /> : null}
          {submitLabel ?? (initial ? "Save changes" : "Create assignment")}
        </Button>
        {onCancel ? (
          <Button
            type="button"
            variant="ghost"
            onClick={onCancel}
            disabled={submitting}
          >
            Cancel
          </Button>
        ) : null}
      </div>
    </form>
  );
}
