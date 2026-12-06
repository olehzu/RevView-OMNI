import type { ReactNode } from "react";

export type Tone = "neutral" | "info" | "success" | "warning" | "danger";

export function Badge({
  tone = "neutral",
  children,
}: {
  tone?: Tone;
  children: ReactNode;
}) {
  return (
    <span className={`ui-badge ui-tone--${tone}`}>
      <span className="ui-badge-dot" aria-hidden="true" />
      {children}
    </span>
  );
}
