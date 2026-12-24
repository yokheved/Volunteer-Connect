import { useCallback, useRef, useState } from "react";
import { Search, Send, Sparkles, UserRound } from "lucide-react";
import AddressAutocomplete from "../components/AddressAutocomplete";
import AgentSearch from "../components/AgentSearch";
import AvailabilityList from "../components/AvailabilityList";
import { ErrorText } from "../components/Messages";
import PageHeader from "../components/PageHeader";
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
const MODES = [
  { id: AGENT_MODE, label: "Smart match (AI agent)", icon: Sparkles },
  { id: QUICK_MODE, label: "Quick search", icon: Search },
];

export default function SearchPage({
  prefill,
  savedSearch,
  onSearchChange,
  onLoggedOut,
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
  const tabRefs = useRef({});

  function changeMode(nextMode) {
    setMode(nextMode);
    onSearchChange({ ...(savedSearch || {}), mode: nextMode });
  }

  // Arrow keys move between the tabs, as in the WAI-ARIA tabs pattern.
  function handleTabKey(event) {
    const index = MODES.findIndex((item) => item.id === mode);
    let next = null;
    if (event.key === "ArrowRight") next = MODES[(index + 1) % MODES.length];
    if (event.key === "ArrowLeft") next = MODES[(index - 1 + MODES.length) % MODES.length];
    if (event.key === "Home") next = MODES[0];
    if (event.key === "End") next = MODES[MODES.length - 1];
    if (!next) return;
    event.preventDefault();
    changeMode(next.id);
    tabRefs.current[next.id]?.focus();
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
    <div className="page">
      <PageHeader
        title="Find a volunteer"
        subtitle={
          prefill && !savedSearch
            ? "Filled in from your rejected request. Edit it and search again."
            : mode === AGENT_MODE
              ? "Describe what you need. The agent ranks the volunteers who fit best and explains why."
              : "Filter by category, time, and location. Results come back right away."
        }
        backTo="/"
      />
      <div className="tabs" role="tablist" aria-label="Search type">
        {MODES.map(({ id, label, icon: Icon }) => (
          <button
            key={id}
            ref={(node) => {
              tabRefs.current[id] = node;
            }}
            type="button"
            role="tab"
            id={`tab-${id}`}
            aria-selected={mode === id}
            aria-controls={`panel-${id}`}
            tabIndex={mode === id ? 0 : -1}
            className={mode === id ? "tab active" : "tab"}
            onClick={() => changeMode(id)}
            onKeyDown={handleTabKey}
          >
            <Icon aria-hidden="true" size={18} />
            {label}
          </button>
        ))}
      </div>
      <section
        className="card"
        role="tabpanel"
        id={`panel-${mode}`}
        aria-labelledby={`tab-${mode}`}
      >
        {mode === AGENT_MODE ? (
          <AgentSearch
            prefill={prefill}
            onLoggedOut={onLoggedOut}
            onRequestVolunteer={onRequestVolunteer}
            onViewVolunteer={onViewVolunteer}
          />
<<<<<<< HEAD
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
=======
        ) : (
          <form onSubmit={handleSearch}>
            <div className="form-grid">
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
                Date
                <input name="date" type="date" value={filters.date} onChange={updateField} />
              </label>
              <label>
                Start time
                <input
                  name="start_time"
                  type="time"
                  value={filters.start_time}
                  onChange={updateField}
                />
              </label>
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
            </div>
            <AddressAutocomplete
              id="search-location"
              label="Location"
              value={filters.locationText}
              onChange={handleLocationText}
              onPlaceSelected={handlePlaceSelected}
              onPlaceCleared={handlePlaceCleared}
            />
            {error ? <ErrorText>{error}</ErrorText> : null}
            <div className="button-row">
              <button type="submit" disabled={searching}>
                <Search aria-hidden="true" size={18} />
                {searching ? "Searching..." : "Search"}
              </button>
            </div>
          </form>
        )}
      </section>
>>>>>>> origin/ui-redesign
      {mode === QUICK_MODE && volunteers ? (
        <section className="results" aria-labelledby="quick-results-title">
          <h2 id="quick-results-title">
            {volunteers.length === 0
              ? "No volunteers match these filters."
              : `${volunteers.length} ${volunteers.length === 1 ? "volunteer" : "volunteers"} found`}
          </h2>
          <div className="card-grid">
            {volunteers.map((volunteer) => (
              <article className="card result-card" key={volunteer.id}>
                <h3 dir="auto">{volunteer.name}</h3>
                <p className="muted" dir="auto">
                  {volunteer.address}
                </p>
                {volunteer.categories.length ? (
                  <ul className="tag-list" aria-label="Categories">
                    {volunteer.categories.map((category) => (
                      <li key={category} className="tag">
                        {category}
                      </li>
                    ))}
                  </ul>
                ) : (
                  <p className="muted">No categories</p>
                )}
                {volunteer.about_me ? (
                  <p className="clamp" dir="auto">
                    {volunteer.about_me}
                  </p>
                ) : null}
                <AvailabilityList windows={volunteer.availability} />
                <div className="button-row card-actions">
                  <button type="button" onClick={() => onRequestVolunteer(volunteer)}>
                    <Send aria-hidden="true" size={18} />
                    Request
                  </button>
                  <button
                    type="button"
                    className="secondary"
                    onClick={() => onViewVolunteer(volunteer.id)}
                  >
                    <UserRound aria-hidden="true" size={18} />
                    View profile
                  </button>
                </div>
              </article>
            ))}
          </div>
        </section>
      ) : null}
    </div>
  );
}
