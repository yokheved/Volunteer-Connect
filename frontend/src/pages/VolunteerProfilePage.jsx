import { useEffect, useState } from "react";
import { Send } from "lucide-react";
import AvailabilityList from "../components/AvailabilityList";
import { ErrorText } from "../components/Messages";
import PageHeader from "../components/PageHeader";
import { setStoredToken } from "../services/authService";
import { getVolunteer } from "../services/clientService";
import { matchLevel } from "../utils/matching";

<<<<<<< HEAD
export default function VolunteerProfilePage({
  volunteerId,
  match,
  onLoggedOut,
  onShowSearch,
  onRequestVolunteer,
}) {
=======
export default function VolunteerProfilePage({ volunteerId, onLoggedOut, onRequestVolunteer }) {
>>>>>>> origin/ui-redesign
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

<<<<<<< HEAD
  const backButton = (
    <button type="button" className="secondary" onClick={onShowSearch}>
      Back to search
    </button>
  );

  const level = match ? matchLevel(match.score) : null;

=======
>>>>>>> origin/ui-redesign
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
<<<<<<< HEAD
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
=======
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
>>>>>>> origin/ui-redesign
      </div>
    </div>
  );
}
