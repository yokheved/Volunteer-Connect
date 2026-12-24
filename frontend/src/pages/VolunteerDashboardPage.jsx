import { useCallback, useEffect, useState } from "react";
import { Check, X } from "lucide-react";
import { ErrorText } from "../components/Messages";
import PageHeader from "../components/PageHeader";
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
      <p className="big">
        {hours.completed} / {hours.goal} hours
      </p>
      <p className="muted">{hours.remaining} hours left</p>
      {hours.progress_percent != null ? (
        <div className="goal-progress">
          <progress
            max="100"
            value={hours.progress_percent}
            aria-label="Progress toward the monthly goal"
          />
          <span>{hours.progress_percent}%</span>
        </div>
      ) : null}
    </>
  );
}

export default function VolunteerDashboardPage({ onLoggedOut }) {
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
      <div className="page">
        <PageHeader title="Dashboard" backTo="/" />
        <section className="card">
          {error ? <ErrorText>{error}</ErrorText> : <p className="lede">Loading...</p>}
        </section>
      </div>
    );
  }

  const next = upcoming[0];

  return (
    <div className="page">
      <PageHeader title={`Dashboard – ${monthTitle(volunteer.monthly_hours.month)}`} backTo="/" />
      {error ? <ErrorText>{error}</ErrorText> : null}
      <div className="dashboard-grid">
        <section className="card" aria-labelledby="goal-title">
          <h2 id="goal-title">Monthly goal</h2>
          <MonthlyGoal hours={volunteer.monthly_hours} />
        </section>

        <section className="card highlight" aria-labelledby="next-title">
          <h2 id="next-title">Next activity</h2>
          {next ? (
            <>
              <p className="big" dir="auto">
                {next.client_name}
              </p>
              <p>
                {next.category} · {formatDate(next.date)} {next.start_time} · {next.duration}h
              </p>
              <p className="muted" dir="auto">
                {next.location}
              </p>
            </>
          ) : (
            <p className="lede">No upcoming activities.</p>
          )}
        </section>

        <section className="card span-2" aria-labelledby="pending-title">
          <h2 id="pending-title">
            Pending requests <span className="count">{pending.length}</span>
          </h2>
          {pending.length === 0 ? (
            <p className="lede">No pending requests.</p>
          ) : (
            <ul className="item-list">
              {pending.map((request) => (
                <li key={request.id} className="list-item list-item--stacked">
                  <p>
                    <strong dir="auto">{request.client_name}</strong> · {request.category} ·{" "}
                    {formatDate(request.date)} {request.start_time} · {request.duration}h
                  </p>
                  <p dir="auto" className="multiline">
                    {request.description}
                  </p>
                  <div className="button-row">
                    <button
                      type="button"
                      className="small"
                      disabled={busyId === request.id}
                      onClick={() => decide(approveRequest, request.id)}
                    >
                      <Check aria-hidden="true" size={16} />
                      Approve
                    </button>
                    <button
                      type="button"
                      className="danger small"
                      disabled={busyId === request.id}
                      onClick={() => decide(rejectRequest, request.id)}
                    >
                      <X aria-hidden="true" size={16} />
                      Reject
                    </button>
                  </div>
                </li>
              ))}
            </ul>
          )}
        </section>

        <section className="card span-2">
          <Schedule days={schedule} nameOf={(request) => request.client_name} />
        </section>
      </div>
    </div>
  );
}
