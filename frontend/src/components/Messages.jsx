import { CircleAlert, CircleCheck } from "lucide-react";

// Errors are announced right away; the icon keeps the meaning without color.
export function ErrorText({ children }) {
  return (
    <p className="error" role="alert">
      <CircleAlert aria-hidden="true" size={18} />
      <span>{children}</span>
    </p>
  );
}

export function Notice({ children }) {
  return (
    <p className="notice" role="status">
      <CircleCheck aria-hidden="true" size={18} />
      <span>{children}</span>
    </p>
  );
}
