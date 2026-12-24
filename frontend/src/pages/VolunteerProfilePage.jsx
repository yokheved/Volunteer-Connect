import { useEffect, useState } from "react";
import AvailabilityList from "../components/AvailabilityList";
import { setStoredToken } from "../services/authService";
import { getVolunteer } from "../services/clientService";
import { matchLevel } from "../utils/matching";

export default function VolunteerProfilePage({
  volunteerId,
  match,
  onLoggedOut,
  onShowSearch,
  onRequestVolunteer,
}) {
  const [volunteer, setVolunteer] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let cancelled = false;
    getVolunteer(volunteerId)
      .then((data) => {
        if (!cancelled) setVolunteer(data);
      })
      .catch((err) => {
        if (cancelled) return;
        if (err.status === 401) {
          setStoredToken(null);
          onLoggedOut(err.message);
          return;
        }
        setError(
          err.status === 404 ? "This volunteer is no longer available." : err.message,
        );
      });
    return () => {
      cancelled = true;
    };
  }, [volunteerId, onLoggedOut]);

  const backButton = (
    <button type="button" className="secondary" onClick={onShowSearch}>
      Back to search
    </button>
  );

  const level = match ? matchLevel(match.score) : null;

  if (!volunteer) {
    return (
      <section className="card">
        <h1>Volunteer profile</h1>
        {error ? <p className="error">{error}</p> : <p className="lede">Loading...</p>}
        <div className="button-row">{backButton}</div>
      </section>
    );
  }

  return (
    <section className="card">
      <h1>{volunteer.name}</h1>
      <p className="lede">{volunteer.address}</p>

      {match ? (
        <div className="search-results">
          <h2>Match</h2>
          <div className={`match-level ${level.tone}`}>
            <span className="match-score">{match.score}</span>
            <span>{level.label}</span>
          </div>
          <div
            className={`match-bar ${level.tone}`}
            role="meter"
            aria-valuemin={0}
            aria-valuemax={100}
            aria-valuenow={match.score}
            aria-label={`Match level ${match.score} out of 100`}
          >
            <span style={{ width: `${match.score}%` }} />
          </div>
          {match.explanation ? <p>{match.explanation}</p> : null}
        </div>
      ) : null}

      <div className="search-results">
        <h2>About me</h2>
        <p>{volunteer.about_me || "—"}</p>
      </div>

      <div className="search-results">
        <h2>Categories</h2>
        <p>{volunteer.categories.length ? volunteer.categories.join(", ") : "No categories"}</p>
      </div>

      <div className="search-results">
        <h2>Availability</h2>
        <AvailabilityList windows={volunteer.availability} />
      </div>

      <div className="button-row">
        <button type="button" onClick={() => onRequestVolunteer(volunteer)}>
          Send request
        </button>
        {backButton}
      </div>
    </section>
  );
}
