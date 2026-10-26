import { useState, type FormEvent } from "react";
import type { Course, CoursePayload } from "../lib/api";
import { cn } from "../lib/utils";
import { Button } from "./ui/Button";
import { Field, Input, Textarea } from "./ui/Input";
import { Spinner } from "./ui/Spinner";

const COLORS = [
  "#4F46E5",
  "#0EA5E9",
  "#10B981",
  "#F59E0B",
  "#EF4444",
  "#EC4899",
  "#8B5CF6",
  "#14B8A6",
];

export function CourseForm({
  initial,
  onSubmit,
  onCancel,
  submitting = false,
  submitLabel,
}: {
  initial?: Course;
  onSubmit: (payload: CoursePayload, files?: { courseBook: File | null; lectureSlides: File[] }) => void;
  onCancel?: () => void;
  submitting?: boolean;
  submitLabel?: string;
}) {
  const [name, setName] = useState(initial?.name ?? "");
  const [code, setCode] = useState(initial?.code ?? "");
  const [term, setTerm] = useState(initial?.term ?? "");
  const [color, setColor] = useState(initial?.color ?? COLORS[0]);
  const [description, setDescription] = useState(initial?.description ?? "");
  const [courseBook, setCourseBook] = useState<File | null>(null);
  const [lectureSlides, setLectureSlides] = useState<File[]>([]);
  const [error, setError] = useState("");

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!name.trim()) {
      setError("Give the course a name.");
      return;
    }
    setError("");
    onSubmit({
      name: name.trim(),
      code: code.trim() || undefined,
      term: term.trim() || undefined,
      color,
      description: description.trim() || undefined,
    }, { courseBook, lectureSlides });
  }

  return (
    <form onSubmit={submit} className="space-y-4">
      <Field label="Course name" htmlFor="course-name">
        <Input
          id="course-name"
          value={name}
          onChange={(event) => setName(event.target.value)}
          placeholder="CS 101 — Introduction to Computing"
          maxLength={120}
          required
        />
      </Field>

      <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Code" htmlFor="course-code">
          <Input
            id="course-code"
            value={code}
            onChange={(event) => setCode(event.target.value)}
            placeholder="CS 101"
            maxLength={24}
          />
        </Field>
        <Field label="Term" htmlFor="course-term">
          <Input
            id="course-term"
            value={term}
            onChange={(event) => setTerm(event.target.value)}
            placeholder="Fall 2026"
            maxLength={32}
          />
        </Field>
      </div>

      <Field label="Color" htmlFor="course-color">
        <div id="course-color" className="flex flex-wrap gap-2 pt-1">
          {COLORS.map((item) => (
            <button
              key={item}
              type="button"
              aria-label={`Use ${item}`}
              aria-pressed={color === item}
              onClick={() => setColor(item)}
              className={cn(
                "h-8 w-8 rounded-full border-2 transition-transform",
                color === item
                  ? "scale-110 border-ink-1"
                  : "border-transparent hover:scale-105",
              )}
              style={{ backgroundColor: item }}
            />
          ))}
        </div>
      </Field>

      <Field
        label="Notes"
        htmlFor="course-description"
        hint="Optional. The instructor, room, or anything you want to remember."
      >
        <Textarea
          id="course-description"
          value={description}
          onChange={(event) => setDescription(event.target.value)}
          rows={3}
          maxLength={2000}
          placeholder="Room 204 · Prof. Chen"
        />
      </Field>

      {!initial ? <div className="grid gap-4 sm:grid-cols-2">
        <Field label="Course book" htmlFor="course-book" hint="PDF · up to 10 MB">
          <Input id="course-book" type="file" accept=".pdf,application/pdf" onChange={(event) => { const file = event.target.files?.[0] ?? null; setCourseBook(file); setLectureSlides((current) => current.slice(0, file ? 11 : 12)); }} />
        </Field>
        <Field label="Lecture slides" htmlFor="course-slides" hint="PDF or PowerPoint · select multiple">
          <Input id="course-slides" type="file" accept=".pdf,.pptx,application/pdf,application/vnd.openxmlformats-officedocument.presentationml.presentation" multiple onChange={(event) => setLectureSlides(Array.from(event.target.files ?? []).slice(0, courseBook ? 11 : 12))} />
        </Field>
      </div> : null}

      {error ? <p className="text-sm text-danger">{error}</p> : null}

      <div className="flex flex-wrap gap-2">
        <Button type="submit" disabled={submitting}>
          {submitting ? <Spinner /> : null}
          {submitLabel ?? (initial ? "Save changes" : "Create course")}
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
