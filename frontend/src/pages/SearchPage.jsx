import { useCallback, useState } from "react";
import AddressAutocomplete from "../components/AddressAutocomplete";
import AgentSearch from "../components/AgentSearch";
import AvailabilityList from "../components/AvailabilityList";
import { setStoredToken } from "../services/authService";
import {
  agentSearchEnabled,
  createSearchRequest,
  searchVolunteers,
} from "../services/clientService";
import { ALLOWED_CATEGORIES } from "../services/volunteerService";
import { MAX_DURATION_HOURS } from "../utils/matching";
import { MIN_TEXT_LENGTH, textTooShort } from "../utils/textRules";

const RADIUS_OPTIONS = [5, 10, 25, 50];
const AGENT_MODE = "agent";
const QUICK_MODE = "quick";

export default function SearchPage({
  prefill,
  savedSearch,
  onSearchChange,
  onLoggedOut,
  onShowProfile,
  onRequestVolunteer,
  onViewVolunteer,
}) {
  // savedSearch is the last search, restored when coming back to this page.
  // prefill is a rejected request whose details start a new search.
  const [filters, setFilters] = useState(
    () =>
      savedSearch?.filters || {
        category: prefill?.category || "",
        description: prefill?.description || "",
        date: prefill?.date || "",
        start_time: prefill?.start_time || "",
        duration: prefill?.duration ? String(prefill.duration) : "",
        locationText: prefill?.location || "",
        radius_km: "10",
      },
  );
  const [place, setPlace] = useState(() => {
    if (savedSearch) return savedSearch.place;
    return prefill
      ? {
          address: prefill.location,
          google_place_id: prefill.google_place_id,
          latitude: prefill.latitude,
          longitude: prefill.longitude,
        }
      : null;
  });
  const [volunteers, setVolunteers] = useState(savedSearch?.volunteers || null);
  const [error, setError] = useState("");
  const [searching, setSearching] = useState(false);
  const [mode, setMode] = useState(savedSearch?.mode || AGENT_MODE);

  function changeMode(nextMode) {
    setMode(nextMode);
    onSearchChange({ ...(savedSearch || {}), mode: nextMode });
  }

  function updateField(event) {
    const { name, value } = event.target;
    setFilters((current) => ({ ...current, [name]: value }));
  }

  const handleLocationText = useCallback((locationText) => {
    setFilters((current) => ({ ...current, locationText }));
  }, []);
  const handlePlaceSelected = useCallback((selected) => setPlace(selected), []);
  const handlePlaceCleared = useCallback(() => setPlace(null), []);

  async function handleSearch(event) {
    event.preventDefault();
    setError("");
    if (filters.locationText.trim() && !place) {
      setError("Choose a location from the suggestions, or clear the field.");
      return;
    }
    if (textTooShort(filters.description)) {
      setError(`Describe the request in at least ${MIN_TEXT_LENGTH} characters.`);
      return;
    }
    if (!filters.date || !filters.start_time || !filters.duration) {
      setError("Fill in the date, start time and duration.");
      return;
    }
    setVolunteers(null);
    setSearching(true);
    try {
      const structuredFilters = {
        category: filters.category,
        date: filters.date,
        start_time: filters.start_time ? filters.start_time.slice(0, 5) : "",
        latitude: place ? String(place.latitude) : "",
        longitude: place ? String(place.longitude) : "",
        radius_km: place ? filters.radius_km : "",
      };
      // Quick search stays on GET /api/volunteers. createSearchRequest is the
      // structured helper when the agent-search flag is off.
      const data = agentSearchEnabled()
        ? await searchVolunteers(structuredFilters)
        : await createSearchRequest(structuredFilters);
      const found = data.volunteers || [];
      setVolunteers(found);
      onSearchChange({ mode, filters, place, volunteers: found });
    } catch (err) {
      if (err.status === 401) {
        setStoredToken(null);
        onLoggedOut(err.message);
        return;
      }
      setVolunteers(null);
      setError(err.message);
    } finally {
      setSearching(false);
    }
  }

  return (
    <section className="card">
      <h1>Search volunteers</h1>
      <div className="mode-switch" role="tablist" aria-label="Search type">
        <button
          type="button"
          role="tab"
          aria-selected={mode === AGENT_MODE}
          className={mode === AGENT_MODE ? "active" : ""}
          onClick={() => changeMode(AGENT_MODE)}
        >
          Smart match (AI agent)
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={mode === QUICK_MODE}
          className={mode === QUICK_MODE ? "active" : ""}
          onClick={() => changeMode(QUICK_MODE)}
        >
          Quick search
        </button>
      </div>
      <p className="lede">
        {prefill && !savedSearch
          ? "Filled in from your rejected request. Edit it and search again."
          : mode === AGENT_MODE
            ? "Describe what you need. The agent ranks the volunteers who fit best and explains why."
            : "Filter by category, time, and location. Results come back right away."}
      </p>
      {mode === AGENT_MODE ? (
        <>
          <AgentSearch
            prefill={prefill}
            onLoggedOut={onLoggedOut}
            onRequestVolunteer={onRequestVolunteer}
            onViewVolunteer={onViewVolunteer}
          />
          <div className="button-row">
            <button type="button" className="secondary" onClick={onShowProfile}>
              Back to profile
            </button>
          </div>
        </>
      ) : null}
      {mode === QUICK_MODE ? (
      <form onSubmit={handleSearch}>
        <label>
          Category
          <select name="category" value={filters.category} onChange={updateField}>
            <option value="">Any category</option>
            {ALLOWED_CATEGORIES.map((category) => (
              <option key={category} value={category}>
                {category}
              </option>
            ))}
          </select>
        </label>
        <label>
          What do you need?
          <textarea
            name="description"
            value={filters.description}
            onChange={updateField}
            rows={4}
            minLength={MIN_TEXT_LENGTH}
            required
          />
        </label>
        <label>
          Date
          <input
            name="date"
            type="date"
            value={filters.date}
            onChange={updateField}
            required
          />
        </label>
        <label>
          Start time
          <input
            name="start_time"
            type="time"
            value={filters.start_time}
            onChange={updateField}
            required
          />
        </label>
        <label>
          Duration (hours)
          <input
            name="duration"
            type="number"
            min="1"
            max={MAX_DURATION_HOURS}
            value={filters.duration}
            onChange={updateField}
            required
          />
        </label>
        <AddressAutocomplete
          id="search-location"
          label="Location"
          value={filters.locationText}
          onChange={handleLocationText}
          onPlaceSelected={handlePlaceSelected}
          onPlaceCleared={handlePlaceCleared}
        />
        <label>
          Distance
          <select
            name="radius_km"
            value={filters.radius_km}
            onChange={updateField}
            disabled={!place}
          >
            {RADIUS_OPTIONS.map((km) => (
              <option key={km} value={String(km)}>
                Within {km} km
              </option>
            ))}
          </select>
        </label>
        {error ? <p className="error">{error}</p> : null}
        <div className="button-row">
          <button type="submit" disabled={searching}>
            {searching ? "Searching..." : "Search"}
          </button>
          <button type="button" className="secondary" onClick={onShowProfile}>
            Back to profile
          </button>
        </div>
      </form>
      ) : null}
      {mode === QUICK_MODE && volunteers ? (
        <div className="search-results">
          {volunteers.length === 0 ? (
            <p className="lede">No volunteers match these filters.</p>
          ) : (
            volunteers.map((volunteer) => (
              <article className="search-result" key={volunteer.id}>
                <h2>{volunteer.name}</h2>
                <p>{volunteer.address}</p>
                {volunteer.about_me ? <p>{volunteer.about_me}</p> : null}
                <p>
                  {volunteer.categories.length
                    ? volunteer.categories.join(", ")
                    : "No categories"}
                </p>
                <AvailabilityList windows={volunteer.availability} />
                <div className="button-row">
                  <button
                    type="button"
                    onClick={() => onRequestVolunteer(volunteer)}
                  >
                    Request
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    onClick={() => onViewVolunteer(volunteer.id)}
                  >
                    View profile
                  </button>
                </div>
              </article>
            ))
          )}
        </div>
      ) : null}
    </section>
  );
}
