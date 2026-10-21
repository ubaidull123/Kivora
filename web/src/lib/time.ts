import { addDays, format, parseISO } from "date-fns";
import { formatInTimeZone, fromZonedTime } from "date-fns-tz";

export function browserTimezone(): string {
  return Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
}

export function formatDue(value: string, timezone: string): string {
  return formatInTimeZone(new Date(value), timezone, "EEE, MMM d · h:mm a");
}

export function formatTime(value: string, timezone: string): string {
  return formatInTimeZone(new Date(value), timezone, "h:mm a");
}

export function localDateIso(value: string, timezone: string): string {
  return formatInTimeZone(new Date(value), timezone, "yyyy-MM-dd");
}

export function formatDueLong(value: string, timezone: string): string {
  return formatInTimeZone(
    new Date(value),
    timezone,
    "EEEE, MMMM d · h:mm a",
  );
}

export function formatNoteDate(value: string, timezone: string): string {
  return formatInTimeZone(new Date(value), timezone, "MMM d");
}

export function toUtcIso(local: string, timezone: string): string {
  return fromZonedTime(local, timezone).toISOString();
}

export function toLocalInput(value: string, timezone: string): string {
  return formatInTimeZone(
    new Date(value),
    timezone,
    "yyyy-MM-dd'T'HH:mm",
  );
}

export function defaultDueLocal(timezone: string): string {
  return `${formatInTimeZone(addDays(new Date(), 1), timezone, "yyyy-MM-dd")}T23:59`;
}

export function todayIso(timezone: string): string {
  return formatInTimeZone(new Date(), timezone, "yyyy-MM-dd");
}

export function monthIso(timezone: string): string {
  return formatInTimeZone(new Date(), timezone, "yyyy-MM");
}

export function dayLabel(value: string, timezone: string): string {
  if (value === todayIso(timezone)) return "Today";
  const tomorrow = formatInTimeZone(
    addDays(new Date(), 1),
    timezone,
    "yyyy-MM-dd",
  );
  if (value === tomorrow) return "Tomorrow";
  return format(parseISO(value), "EEEE, MMM d");
}

export function calendarMonthLabel(month: string): string {
  return format(parseISO(`${month}-01`), "MMMM yyyy");
}

export function isOverdue(value: string): boolean {
  return new Date(value).getTime() < Date.now();
}
