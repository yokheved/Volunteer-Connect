import { useEffect, useState } from "react";
import { Send } from "lucide-react";
import AvailabilityList from "../components/AvailabilityList";
import { ErrorText } from "../components/Messages";
import PageHeader from "../components/PageHeader";
import { setStoredToken } from "../services/authService";
import { getVolunteer } from "../services/clientService";
import { matchLevel } from "../utils/matching";

export default function VolunteerProfilePage({
  volunteerId,
  match,
  onLoggedOut,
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

  const level = match ? matchLevel(match.score) : null;

  if (!volunteer) {
    return (
      <div className="page">
        <PageHeader title="Volunteer profile" backTo="/search" />
        <section className="card">
          {error ? <ErrorText>{error}</ErrorText> : <p className="lede">Loading...</p>}
        </section>
      </div>
    );
  }

  return (
    <div className="page">
      <PageHeader
        title={volunteer.name}
        titleDir="auto"
        subtitle={volunteer.address}
        backTo="/search"
        actions={
          <button type="button" onClick={() => onRequestVolunteer(volunteer)}>
            <Send aria-hidden="true" size={18} />
            Send request
          </button>
        }
      />
      <div className="dashboard-grid">
        {match ? (
          <section className="card span-2" aria-labelledby="match-title">
            <h2 id="match-title">Match</h2>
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
            {match.explanation ? <p dir="auto">{match.explanation}</p> : null}
          </section>
        ) : null}
        <section className="card span-2" aria-labelledby="about-title">
          <h2 id="about-title">About me</h2>
          <p dir="auto" className="multiline">
            {volunteer.about_me || "—"}
          </p>
        </section>
        <section className="card" aria-labelledby="categories-title">
          <h2 id="categories-title">Categories</h2>
          {volunteer.categories.length ? (
            <ul className="tag-list">
              {volunteer.categories.map((category) => (
                <li key={category} className="tag">
                  {category}
                </li>
              ))}
            </ul>
          ) : (
            <p className="muted">No categories</p>
          )}
        </section>
        <section className="card" aria-labelledby="availability-title">
          <h2 id="availability-title">Availability</h2>
          <AvailabilityList windows={volunteer.availability} />
        </section>
      </div>
    </div>
  );
}
