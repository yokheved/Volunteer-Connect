import { apiRequest } from "./api";

export function createVolunteerRequest(payload) {
  return apiRequest("/api/requests", { method: "POST", body: payload });
}

export function listMyClientRequests(filters = {}) {
  const params = new URLSearchParams();
  for (const key of ["status", "from", "to"]) {
    if (filters[key]) params.set(key, filters[key]);
  }
  const query = params.toString();
  return apiRequest(`/api/clients/me/requests${query ? `?${query}` : ""}`);
}

export function getVolunteer(volunteerId) {
  return apiRequest(`/api/volunteers/${volunteerId}`);
}

export function agentSearchEnabled() {
  const flag = String(import.meta.env.VITE_AGENT_SEARCH || "")
    .trim()
    .toLowerCase();
  return flag === "true" || flag === "yes";
}

export function createSearchRequest(filters) {
  if (agentSearchEnabled()) {
    return createMatchingRequest(matchingBody(filters));
  }
  return searchVolunteers(filters);
}

export function searchVolunteers(filters) {
  const params = new URLSearchParams();
  Object.entries(filters).forEach(([key, value]) => {
    const trimmed = typeof value === "string" ? value.trim() : value;
    if (trimmed) {
      params.set(key, trimmed);
    }
  });
  const query = params.toString();
  return apiRequest(`/api/volunteers${query ? `?${query}` : ""}`);
}

export function createMatchingRequest(payload) {
  return apiRequest("/api/matching", { method: "POST", body: payload });
}

export function getMatchingRequest(matchingId) {
  return apiRequest(`/api/matching/${matchingId}`);
}

function matchingBody(filters) {
  const body = {
    category: filters.category,
    description: filters.description,
  };
  if (filters.date || filters.start_time || filters.duration) {
    body.date = filters.date;
    body.start_time = filters.start_time;
    body.duration = Number(filters.duration);
  }
  if (filters.radius_km) {
    body.radius_km = Number(filters.radius_km);
  }
  return body;
}
