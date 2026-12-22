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

export function createSearchRequest(filters) {
  //if in .env agent_search is true or yes, call matching service, otherwise call volunteer service
  if (env.VITE_AGENT_SEARCH === "true" || env.VITE_AGENT_SEARCH === "yes") {
    return searchMatchings(filters);
  } else {
    return searchVolunteers(filters);
  }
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

export function searchMatchings(filters) {
  return apiRequest(`/api/matching`, { method: "POST", body: filters });
}
