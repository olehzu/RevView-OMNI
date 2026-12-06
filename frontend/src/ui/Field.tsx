import { useId } from "react";
import type { ComponentPropsWithoutRef, ReactNode } from "react";

type FieldProps = {
  label: string;
  hint?: string;
  error?: string;
  required?: boolean;
  children: (control: {
    id: string;
    required?: boolean;
    "aria-describedby"?: string;
    "aria-invalid"?: true;
  }) => ReactNode;
};

export function Field({ label, hint, error, required, children }: FieldProps) {
  const id = useId();
  const hintId = hint ? `${id}-hint` : undefined;
  const errorId = error ? `${id}-error` : undefined;

  return (
    <div className="ui-field">
      <label htmlFor={id}>
        {label}
        {required && <span aria-hidden="true"> *</span>}
      </label>
      {children({
        id,
        required,
        "aria-describedby":
          [hintId, errorId].filter(Boolean).join(" ") || undefined,
        "aria-invalid": error ? true : undefined,
      })}
      {hintId && (
        <div id={hintId} className="ui-field-hint">
          {hint}
        </div>
      )}
      {errorId && (
        <div id={errorId} className="ui-field-error">
          {error}
        </div>
      )}
    </div>
  );
}

export function TextInput({
  className = "",
  ...props
}: ComponentPropsWithoutRef<"input">) {
  return <input {...props} className={`ui-control ${className}`} />;
}

export function Select({
  className = "",
  ...props
}: ComponentPropsWithoutRef<"select">) {
  return <select {...props} className={`ui-control ${className}`} />;
}

export function TextArea({
  className = "",
  ...props
}: ComponentPropsWithoutRef<"textarea">) {
  return <textarea {...props} className={`ui-control ${className}`} />;
}
