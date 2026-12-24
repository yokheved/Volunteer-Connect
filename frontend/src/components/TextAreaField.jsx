import { useId } from "react";
import { MIN_TEXT_LENGTH } from "../utils/textRules";

// A free-text field with a character count. dir="auto" lets Hebrew text run
// right to left while the rest of the page stays left to right.
export default function TextAreaField({
  label,
  name,
  value,
  onChange,
  hint,
  placeholder,
  required = true,
  rows = 4,
}) {
  const id = useId();
  const hintId = `${id}-hint`;
  return (
    <div className="field">
      <label htmlFor={id}>{label}</label>
      <textarea
        id={id}
        name={name}
        value={value}
        onChange={onChange}
        rows={rows}
        minLength={MIN_TEXT_LENGTH}
        placeholder={placeholder}
        aria-describedby={hintId}
        dir="auto"
        required={required}
      />
      <span id={hintId} className="hint">
        At least {MIN_TEXT_LENGTH} characters ({value.trim().length} so far).
        {hint ? ` ${hint}` : ""}
      </span>
    </div>
  );
}
