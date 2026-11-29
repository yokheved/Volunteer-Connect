import { useCallback, useEffect, useState } from "react";
import { setStoredToken } from "../services/authService";
import { approveRequest, rejectRequest } from "../services/requestService";
import { getMyVolunteer, listMyVolunteerRequests } from "../services/volunteerService";
import Schedule from "../components/Schedule";
import { formatDate, toIsoDate, upcomingAndSchedule } from "../utils/requestTime";

function monthTitle(month) {
  const [year, number] = month.split("-").map(Number);
  return new Date(year, number - 1, 1).toLocaleDateString("en-GB", {
    month: "long",
    year: "numeric",
  });
}

function MonthlyGoal({ hours }) {
  if (hours.goal == null) {
    return (
      <>
        <p>{hours.completed} hours completed this month.</p>
        <p className="lede">Set a monthly goal in your profile to track your progress.</p>
      </>
    );
  }
  return (
    <>
      <p>
        {hours.completed} / {hours.goal} hours · {hours.remaining} hours left
      </p>
      {hours.progress_percent != null ? (
        <div className="goal-progress">
          <progress max="100" value={hours.progress_percent} />
          <span>{hours.progress_percent}%</span>
        </div>
      ) : null}
    </>
  );
}

export default function VolunteerDashboardPage({ onLoggedOut, onShowProfile }) {
  const [volunteer, setVolunteer] = useState(null);
  const [pending, setPending] = useState(null);
  const [upcoming, setUpcoming] = useState(null);
  const [schedule, setSchedule] = useState([]);
  const [error, setError] = useState("");
  const [busyId, setBusyId] = useState(null);

  const handleError = useCallback(
    (err) => {
      if (err.status === 401) {
        setStoredToken(null);
        onLoggedOut(err.message);
        return;
      }
      setError(err.message);
    },
    [onLoggedOut],
  );

  const load = useCallback(async () => {
    try {
      // The server closes requests whose time has passed before it answers.
      const [me, pendingRequests, approvedRequests] = await Promise.all([
        getMyVolunteer(),
        listMyVolunteerRequests({ status: "PENDING" }),
        listMyVolunteerRequests({ status: "APPROVED", from: toIsoDate(new Date()) }),
      ]);
      const next = upcomingAndSchedule(approvedRequests);
      setVolunteer(me);
      setPending(pendingRequests);
      setUpcoming(next.upcoming);
      setSchedule(next.schedule);
    } catch (err) {
      handleError(err);
    }
  }, [handleError]);

  useEffect(() => {
    load();
  }, [load]);

  async function decide(action, requestId) {
    setError("");
    setBusyId(requestId);
    try {
      await action(requestId);
    } catch (err) {
      handleError(err);
      if (err.status === 401) return;
    } finally {
      setBusyId(null);
    }
    // Reload even after a 409, so the lists show what the server has now.
    await load();
  }

  if (!volunteer || !pending || !upcoming) {
    return (
      <section className="card">
        <h1>Dashboard</h1>
        {error ? <p className="error">{error}</p> : <p className="lede">Loading...</p>}
      </section>
    );
  }

  const next = upcoming[0];

  return (
    <section className="card">
      <h1>Dashboard – {monthTitle(volunteer.monthly_hours.month)}</h1>
      {error ? <p className="error">{error}</p> : null}

      <div className="search-results">
        <h2>Monthly goal</h2>
        <MonthlyGoal hours={volunteer.monthly_hours} />
      </div>

      <div className="search-results">
        <h2>Next activity</h2>
        {next ? (
          <article className="search-result">
            <p>
              {next.client_name} · {next.category} · {formatDate(next.date)} {next.start_time}{" "}
              · {next.duration}h
            </p>
            <p>{next.location}</p>
          </article>
        ) : (
          <p className="lede">No upcoming activities.</p>
        )}
      </div>

      <div className="search-results">
        <h2>Pending requests ({pending.length})</h2>
        {pending.length === 0 ? (
          <p className="lede">No pending requests.</p>
        ) : (
          pending.map((request) => (
            <article key={request.id} className="search-result">
              <p>
                {request.client_name} · {request.category} · {formatDate(request.date)}{" "}
                {request.start_time} · {request.duration}h
              </p>
              <p>{request.description}</p>
              <div className="button-row">
                <button
                  type="button"
                  disabled={busyId === request.id}
                  onClick={() => decide(approveRequest, request.id)}
                >
                  Approve
                </button>
                <button
                  type="button"
                  className="danger"
                  disabled={busyId === request.id}
                  onClick={() => decide(rejectRequest, request.id)}
                >
                  Reject
                </button>
              </div>
            </article>
          ))
        )}
      </div>

      <Schedule days={schedule} nameOf={(request) => request.client_name} />

      <div className="button-row">
        <button type="button" className="secondary" onClick={onShowProfile}>
          Back to profile
        </button>
      </div>
    </section>
  );
}
