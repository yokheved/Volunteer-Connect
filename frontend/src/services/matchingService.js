import { apiRequest } from "./api";

export function createMatchingRequest(payload) {
  return apiRequest("/api/matching", { method: "POST", body: payload });
}

export function getMatchingRequest(matchingId) {
  return apiRequest(`/api/matching/${matchingId}`);
}
