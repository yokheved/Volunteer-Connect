import { useCallback, useEffect, useState } from "react";
import { setStoredToken } from "../services/authService";
import { approveRequest, rejectRequest } from "../services/requestService";
import { getMyVolunteer, listMyVolunteerRequests } from "../services/volunteerService";

const SCHEDULE_DAYS = 14;

function formatDate(isoDate) {
  const [year, month, day] = isoDate.split("-");
  return `${day}/${month}/${year}`;
}

function toIsoDate(value) {
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${value.getFullYear()}-${month}-${day}`;
}

function activityStart(request) {
  const [year, month, day] = request.date.split("-").map(Number);
  const [hours, minutes] = request.start_time.split(":").map(Number);
  return new Date(year, month - 1, day, hours, minutes);
}

function activityEnd(request) {
  const end = activityStart(request);
  end.setHours(end.getHours() + request.duration);
  return end;
}

function formatTime(value) {
  return `${String(value.getHours()).padStart(2, "0")}:${String(value.getMinutes()).padStart(2, "0")}`;
}

function monthTitle(month) {
  const [year, number] = month.split("-").map(Number);
  return new Date(year, number - 1, 1).toLocaleDateString("en-GB", {
    month: "long",
    year: "numeric",
  });
}

function dayTitle(isoDate) {
  const [year, month, day] = isoDate.split("-").map(Number);
  const weekday = new Date(year, month - 1, day).toLocaleDateString("en-GB", {
    weekday: "short",
  });
  return `${weekday} ${String(day).padStart(2, "0")}/${String(month).padStart(2, "0")}`;
}

function groupByDate(requests) {
  const groups = [];
  for (const request of requests) {
    const last = groups[groups.length - 1];
    if (last && last.date === request.date) {
      last.items.push(request);
    } else {
      groups.push({ date: request.date, items: [request] });
    }
  }
  return groups;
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
      const now = new Date();
      const lastScheduleDay = new Date(now);
      lastScheduleDay.setDate(lastScheduleDay.getDate() + SCHEDULE_DAYS - 1);
      // An activity in progress is still upcoming; one that already ended today is not.
      const upcomingRequests = approvedRequests.filter((request) => activityEnd(request) > now);
      setVolunteer(me);
      setPending(pendingRequests);
      setUpcoming(upcomingRequests);
      setSchedule(
        groupByDate(
          upcomingRequests.filter((request) => request.date <= toIsoDate(lastScheduleDay)),
        ),
      );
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

      <div className="search-results">
        <h2>Schedule – next {SCHEDULE_DAYS} days</h2>
        {schedule.length === 0 ? (
          <p className="lede">Nothing scheduled.</p>
        ) : (
          <dl className="schedule">
            {schedule.map((day) => (
              <div key={day.date} className="schedule-day">
                <dt>{dayTitle(day.date)}</dt>
                {day.items.map((request) => (
                  <dd key={request.id}>
                    {request.start_time}–{formatTime(activityEnd(request))} {request.category} ·{" "}
                    {request.client_name}
                  </dd>
                ))}
              </div>
            ))}
          </dl>
        )}
      </div>

      <div className="button-row">
        <button type="button" className="secondary" onClick={onShowProfile}>
          Back to profile
        </button>
      </div>
    </section>
  );
}
