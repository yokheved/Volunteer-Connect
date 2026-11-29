import { useCallback, useEffect, useState } from "react";
import Schedule from "../components/Schedule";
import { setStoredToken } from "../services/authService";
import { listMyClientRequests } from "../services/clientService";
import { formatDate, statusLabel, toIsoDate, upcomingAndSchedule } from "../utils/requestTime";

const COMPLETED_SHOWN = 10;

function RequestRow({ request }) {
  return (
    <article className="search-result">
      <p>
        To: {request.volunteer_name} · {request.category} · {formatDate(request.date)}{" "}
        {request.start_time} · {request.duration}h
      </p>
      <div className="request-footer">
        <span className={`status status-${request.status.toLowerCase()}`}>
          {statusLabel(request.status)}
        </span>
      </div>
    </article>
  );
}

function RequestSection({ title, requests, total, empty }) {
  return (
    <div className="search-results">
      <h2>
        {title} ({total ?? requests.length})
      </h2>
      {requests.length === 0 ? (
        <p className="lede">{empty}</p>
      ) : (
        requests.map((request) => <RequestRow key={request.id} request={request} />)
      )}
    </div>
  );
}

export default function ClientDashboardPage({ onLoggedOut, onShowProfile }) {
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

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
      const [pending, approved, completed] = await Promise.all([
        listMyClientRequests({ status: "PENDING" }),
        listMyClientRequests({ status: "APPROVED", from: toIsoDate(new Date()) }),
        listMyClientRequests({ status: "COMPLETED" }),
      ]);
      const { upcoming, schedule } = upcomingAndSchedule(approved);
      setData({ pending, upcoming, schedule, completed: [...completed].reverse() });
    } catch (err) {
      handleError(err);
    }
  }, [handleError]);

  useEffect(() => {
    load();
  }, [load]);

  if (!data) {
    return (
      <section className="card">
        <h1>Client dashboard</h1>
        {error ? <p className="error">{error}</p> : <p className="lede">Loading...</p>}
      </section>
    );
  }

  const next = data.upcoming[0];

  return (
    <section className="card">
      <h1>Client dashboard</h1>
      {error ? <p className="error">{error}</p> : null}

      <div className="search-results">
        <h2>Next activity</h2>
        {next ? (
          <article className="search-result">
            <p>
              {next.volunteer_name} · {next.category} · {formatDate(next.date)}{" "}
              {next.start_time} · {next.duration}h
            </p>
            <p>{next.location}</p>
          </article>
        ) : (
          <p className="lede">No upcoming activities.</p>
        )}
      </div>

      <RequestSection
        title="Pending requests"
        requests={data.pending}
        empty="No pending requests."
      />
      <RequestSection
        title="Approved requests"
        requests={data.upcoming}
        empty="No approved requests."
      />
      <Schedule days={data.schedule} nameOf={(request) => request.volunteer_name} />
      <RequestSection
        title="Completed activities"
        requests={data.completed.slice(0, COMPLETED_SHOWN)}
        total={data.completed.length}
        empty="No completed activities yet."
      />

      <div className="button-row">
        <button type="button" className="secondary" onClick={onShowProfile}>
          Back to profile
        </button>
      </div>
    </section>
  );
}
