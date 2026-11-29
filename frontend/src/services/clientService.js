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
