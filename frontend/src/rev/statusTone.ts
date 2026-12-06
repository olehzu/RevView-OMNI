import type { Tone } from "../ui/Badge";
import type { ReviewPackageStatus } from "./reviewPackage";

const reviewTones: Record<ReviewPackageStatus, Tone> = {
  "In preparation": "neutral",
  "Materials assembled": "success",
  "Pending build validation": "warning",
  Notified: "info",
};

const ticketTones = new Map<string, Tone>([
  ["In Progress", "info"],
  ["Ready for Review", "success"],
  ["Blocked", "warning"],
]);

export function reviewStatusTone(status: ReviewPackageStatus): Tone {
  return reviewTones[status];
}

export function ticketStatusTone(status: string): Tone {
  return ticketTones.get(status) ?? "neutral";
}
