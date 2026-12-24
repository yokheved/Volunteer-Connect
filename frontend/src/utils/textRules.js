// About Me and request descriptions feed the semantic search, so a few words
// are not enough. The server enforces the same minimum.
export const MIN_TEXT_LENGTH = 30;

export function textTooShort(value) {
  return (value || "").trim().length < MIN_TEXT_LENGTH;
}
