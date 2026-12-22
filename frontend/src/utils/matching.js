// Volunteers shown before "Show more".
export const INITIAL_RESULTS_SHOWN = 3;

// How often the page asks whether the agent has finished.
export const MATCHING_POLL_MS = 5000;

export const MATCHING_RADIUS_OPTIONS = [5, 10, 25, 50];

// Match level shown next to the agent's 0-100 score. Highest minimum first.
export const MATCH_LEVELS = [
  { minimum: 80, label: "High match", tone: "high" },
  { minimum: 60, label: "Good match", tone: "good" },
  { minimum: 0, label: "Partial match", tone: "partial" },
];

export function matchLevel(score) {
  return MATCH_LEVELS.find((level) => score >= level.minimum) || MATCH_LEVELS.at(-1);
}
export const MAX_DURATION_HOURS = 12;

const STORAGE_KEY = "matching_request_id";

// The id of the matching request being waited for, so returning to the page
// keeps waiting. Storage can be unavailable; the page then just starts fresh.
export function loadMatchingId() {
  try {
    const value = sessionStorage.getItem(STORAGE_KEY);
    return value ? Number(value) : null;
  } catch {
    return null;
  }
}

export function saveMatchingId(matchingId) {
  try {
    if (matchingId) {
      sessionStorage.setItem(STORAGE_KEY, String(matchingId));
    } else {
      sessionStorage.removeItem(STORAGE_KEY);
    }
  } catch {
    // Nothing to do: the search still works without remembering it.
  }
}
