import type { ReactNode } from "react";
import type { Tone } from "./Badge";

const symbols = { info: "i", success: "✓", warning: "!", danger: "!" };

export function Alert({
  tone = "info",
  title,
  children,
  announcement,
}: {
  tone?: Exclude<Tone, "neutral">;
  title: string;
  children?: ReactNode;
  announcement?: "polite" | "assertive";
}) {
  return (
    <div
      className={`ui-alert ui-tone--${tone}`}
      role={
        announcement === "assertive"
          ? "alert"
          : announcement === "polite"
            ? "status"
            : undefined
      }
    >
      <span className="ui-alert-icon" aria-hidden="true">
        {symbols[tone]}
      </span>
      <div>
        <strong>{title}</strong>
        {children && <div className="ui-alert-body">{children}</div>}
      </div>
    </div>
  );
}
