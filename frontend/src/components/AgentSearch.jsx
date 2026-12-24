import { useEffect, useState } from "react";
import { RotateCcw, Send, Sparkles, UserRound } from "lucide-react";
import { ErrorText } from "./Messages";
import TextAreaField from "./TextAreaField";
import { setStoredToken } from "../services/authService";
import { getVolunteer } from "../services/clientService";
import { createMatchingRequest, getMatchingRequest } from "../services/matchingService";
import { ALLOWED_CATEGORIES } from "../services/volunteerService";
import {
  INITIAL_RESULTS_SHOWN,
  MATCHING_POLL_MS,
  MATCHING_RADIUS_OPTIONS,
  MAX_DURATION_HOURS,
  loadMatchingId,
  matchLevel,
  saveMatchingId,
} from "../utils/matching";
import { MIN_TEXT_LENGTH, textTooShort } from "../utils/textRules";

const WORKING = ["QUEUED", "PROCESSING"];

function initialForm(prefill) {
  return {
    category: prefill?.category || "",
    description: prefill?.description || "",
    date: prefill?.date || "",
    start_time: prefill?.start_time ? prefill.start_time.slice(0, 5) : "",
    duration: prefill?.duration ? String(prefill.duration) : "",
    radius_km: "",
  };
}

export default function AgentSearch({
  prefill,
  onLoggedOut,
  onRequestVolunteer,
  onViewVolunteer,
}) {
  const [form, setForm] = useState(() => initialForm(prefill));
  const [matchingId, setMatchingId] = useState(() => loadMatchingId());
  const [status, setStatus] = useState(() => (loadMatchingId() ? "QUEUED" : null));
  const [results, setResults] = useState(null);
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [showAll, setShowAll] = useState(false);

  function updateField(event) {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  }

  function handleAuthError(err) {
    if (err.status === 401) {
      setStoredToken(null);
      onLoggedOut(err.message);
      return true;
    }
    return false;
  }

  useEffect(() => {
    if (!matchingId) return undefined;
    let cancelled = false;
    let timer = null;

    async function poll() {
      try {
        const matching = await getMatchingRequest(matchingId);
        if (cancelled) return;
        setStatus(matching.status);
        if (WORKING.includes(matching.status)) {
          timer = setTimeout(poll, MATCHING_POLL_MS);
          return;
        }
        if (matching.status === "FAILED") {
          setError("The agent could not finish this search. Try again.");
          return;
        }
        const ranked = matching.result || [];
        const profiles = await Promise.all(
          ranked.map((item) => getVolunteer(item.volunteer_id).catch(() => null)),
        );
        if (cancelled) return;
        setResults(
          ranked
            .map((item, index) => ({ ...item, volunteer: profiles[index] }))
            .filter((item) => item.volunteer),
        );
      } catch (err) {
        if (cancelled || handleAuthError(err)) return;
        if (err.status === 404) {
          // A matching request from another session or user: start fresh.
          saveMatchingId(null);
          setMatchingId(null);
          setStatus(null);
          return;
        }
        setError(err.message);
        timer = setTimeout(poll, MATCHING_POLL_MS);
      }
    }

    poll();
    return () => {
      cancelled = true;
      clearTimeout(timer);
    };
    // handleAuthError only calls props that do not change while waiting.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [matchingId]);

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    if (!form.category) {
      setError("Choose a category.");
      return;
    }
    if (textTooShort(form.description)) {
      setError(`Describe the request in at least ${MIN_TEXT_LENGTH} characters.`);
      return;
    }
    if (!form.date || !form.start_time || !form.duration) {
      setError("Fill in the date, start time and duration.");
      return;
    }

    const payload = {
      category: form.category,
      description: form.description.trim(),
      date: form.date,
      start_time: form.start_time.slice(0, 5),
      duration: Number(form.duration),
    };
    if (form.radius_km) payload.radius_km = Number(form.radius_km);

    setSubmitting(true);
    try {
      const created = await createMatchingRequest(payload);
      saveMatchingId(created.id);
      setResults(null);
      setShowAll(false);
      setStatus(created.status);
      setMatchingId(created.id);
    } catch (err) {
      if (!handleAuthError(err)) setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  function startOver() {
    saveMatchingId(null);
    setMatchingId(null);
    setStatus(null);
    setResults(null);
    setError("");
    setShowAll(false);
  }

  const waiting = matchingId && WORKING.includes(status);
  const finished = matchingId && !waiting;
  const shown = results && !showAll ? results.slice(0, INITIAL_RESULTS_SHOWN) : results;

  if (waiting) {
    return (
      <div className="matching-wait" role="status" aria-live="polite">
        <div className="spinner" aria-hidden="true" />
        <p>
          <strong>The agent is looking for suitable volunteers...</strong>
        </p>
        <p className="lede">
          It checks availability, experience and travel time. This can take a few minutes; you
          can leave this page and come back.
        </p>
        <div>
          <button type="button" className="secondary" onClick={startOver}>
            Cancel and start a new search
          </button>
        </div>
      </div>
    );
  }

  if (finished) {
    return (
      <div className="search-results">
        {error ? <ErrorText>{error}</ErrorText> : null}
        {status === "DONE" && results === null && !error ? (
          <p className="lede">Loading the results...</p>
        ) : null}
        {status === "DONE" && results && results.length === 0 ? (
          <p className="lede">
            No suitable volunteers were found. Try another date, a wider distance, or the quick
            search.
          </p>
        ) : null}
        {shown && shown.length ? (
          <div className="match-table-wrap">
            <table className="match-table">
              <caption>
                Volunteers ranked by the agent, best match first. The match level is the
                agent&apos;s score out of 100.
              </caption>
              <thead>
                <tr>
                  <th scope="col">#</th>
                  <th scope="col">Volunteer</th>
                  <th scope="col">Match level</th>
                  <th scope="col">Why this volunteer</th>
                  <th scope="col">
                    <span className="visually-hidden">Actions</span>
                  </th>
                </tr>
              </thead>
              <tbody>
                {shown.map((item, index) => {
                  const level = matchLevel(item.score);
                  return (
                    <tr key={item.volunteer_id}>
                      <td data-label="Rank" className="match-rank">
                        {index + 1}
                      </td>
                      <td data-label="Volunteer">
                        <strong dir="auto">{item.volunteer.name}</strong>
                        <span className="match-sub" dir="auto">
                          {item.volunteer.address}
                        </span>
                        <span className="match-sub">{item.volunteer.categories.join(", ")}</span>
                      </td>
                      <td data-label="Match level">
                        <div className={`match-level ${level.tone}`}>
                          <span className="match-score">{item.score}</span>
                          <span>{level.label}</span>
                        </div>
                        <div
                          className={`match-bar ${level.tone}`}
                          role="meter"
                          aria-valuemin={0}
                          aria-valuemax={100}
                          aria-valuenow={item.score}
                          aria-label={`Match level ${item.score} out of 100`}
                        >
                          <span style={{ width: `${item.score}%` }} />
                        </div>
                      </td>
                      <td data-label="Why" className="match-explanation">
                        <div dir="auto">{item.explanation}</div>
                      </td>
                      <td data-label="" className="match-actions">
                        <button
                          type="button"
                          className="small"
                          onClick={() => onRequestVolunteer(item.volunteer)}
                        >
                          <Send aria-hidden="true" size={16} />
                          Request
                        </button>
                        <button
                          type="button"
<<<<<<< HEAD
                          className="secondary"
                          onClick={() =>
                            onViewVolunteer(item.volunteer_id, {
                              score: item.score,
                              explanation: item.explanation,
                            })
                          }
=======
                          className="secondary small"
                          onClick={() => onViewVolunteer(item.volunteer_id)}
>>>>>>> origin/ui-redesign
                        >
                          <UserRound aria-hidden="true" size={16} />
                          View profile
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        ) : null}
        <div className="button-row">
          {results && results.length > INITIAL_RESULTS_SHOWN && !showAll ? (
            <button type="button" className="secondary" onClick={() => setShowAll(true)}>
              Show more ({results.length - INITIAL_RESULTS_SHOWN})
            </button>
          ) : null}
          <button type="button" className="secondary" onClick={startOver}>
            <RotateCcw aria-hidden="true" size={18} />
            {status === "FAILED" ? "Try again" : "New search"}
          </button>
        </div>
      </div>
    );
  }

  return (
    <form onSubmit={handleSubmit}>
      <label>
        Category
        <select name="category" value={form.category} onChange={updateField} required>
          <option value="">Choose a category</option>
          {ALLOWED_CATEGORIES.map((category) => (
            <option key={category} value={category}>
              {category}
            </option>
          ))}
        </select>
      </label>
<<<<<<< HEAD
      <label>
        What do you need?
        <textarea
          name="description"
          value={form.description}
          onChange={updateField}
          rows={4}
          minLength={MIN_TEXT_LENGTH}
          placeholder="For example: my 85-year-old mother needs patient help with grocery shopping."
          required
        />
        <span className="hint">
          At least {MIN_TEXT_LENGTH} characters ({form.description.trim().length} so far). The
          agent matches volunteers by what you write here.
        </span>
      </label>
      <label>
        Date
        <input name="date" type="date" value={form.date} onChange={updateField} required />
      </label>
      <label>
        Start time
        <input
          name="start_time"
          type="time"
          value={form.start_time}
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
          value={form.duration}
          onChange={updateField}
          required
        />
      </label>
=======
      <TextAreaField
        label="What do you need?"
        name="description"
        value={form.description}
        onChange={updateField}
        placeholder="For example: my 85-year-old mother needs patient help with grocery shopping."
        hint="The agent matches volunteers by what you write here. You can write in Hebrew or English."
      />
      <fieldset>
        <legend>When (optional)</legend>
        <p className="hint">Fill in all three, or leave them empty.</p>
        <div className="form-grid form-grid--3">
          <label>
            Date
            <input name="date" type="date" value={form.date} onChange={updateField} />
          </label>
          <label>
            Start time
            <input name="start_time" type="time" value={form.start_time} onChange={updateField} />
          </label>
          <label>
            Duration (hours)
            <input
              name="duration"
              type="number"
              min="1"
              max={MAX_DURATION_HOURS}
              value={form.duration}
              onChange={updateField}
            />
          </label>
        </div>
      </fieldset>
>>>>>>> origin/ui-redesign
      <label>
        Distance from your address
        <select name="radius_km" value={form.radius_km} onChange={updateField}>
          <option value="">Any distance</option>
          {MATCHING_RADIUS_OPTIONS.map((km) => (
            <option key={km} value={String(km)}>
              Within {km} km
            </option>
          ))}
        </select>
      </label>
      {error ? <ErrorText>{error}</ErrorText> : null}
      <div className="button-row">
        <button type="submit" disabled={submitting}>
          <Sparkles aria-hidden="true" size={18} />
          {submitting ? "Sending..." : "Find volunteers"}
        </button>
      </div>
    </form>
  );
}
