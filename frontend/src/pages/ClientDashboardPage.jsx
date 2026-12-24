import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Search } from "lucide-react";
import { ErrorText } from "../components/Messages";
import PageHeader from "../components/PageHeader";
import Schedule from "../components/Schedule";
import { setStoredToken } from "../services/authService";
import { listMyClientRequests } from "../services/clientService";
import { formatDate, statusLabel, toIsoDate, upcomingAndSchedule } from "../utils/requestTime";

const COMPLETED_SHOWN = 10;

function RequestRow({ request }) {
  return (
    <li className="list-item">
      <p>
        To: <span dir="auto">{request.volunteer_name}</span> · {request.category} ·{" "}
        {formatDate(request.date)} {request.start_time} · {request.duration}h
      </p>
      <span className={`status status-${request.status.toLowerCase()}`}>
        {statusLabel(request.status)}
      </span>
    </li>
  );
}

function RequestSection({ id, title, requests, total, empty, className = "card" }) {
  return (
    <section className={className} aria-labelledby={id}>
      <h2 id={id}>
        {title} <span className="count">{total ?? requests.length}</span>
      </h2>
      {requests.length === 0 ? (
        <p className="lede">{empty}</p>
      ) : (
        <ul className="item-list">
          {requests.map((request) => (
            <RequestRow key={request.id} request={request} />
          ))}
        </ul>
      )}
    </section>
  );
}

export default function ClientDashboardPage({ onLoggedOut }) {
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

  const header = (
    <PageHeader
      title="Client dashboard"
      backTo="/"
      actions={
        <Link to="/search" className="button">
          <Search aria-hidden="true" size={18} />
          Find volunteers
        </Link>
      }
    />
  );

  if (!data) {
    return (
      <div className="page">
        {header}
        <section className="card">
          {error ? <ErrorText>{error}</ErrorText> : <p className="lede">Loading...</p>}
        </section>
      </div>
    );
  }

  const next = data.upcoming[0];

  return (
    <div className="page">
      {header}
      {error ? <ErrorText>{error}</ErrorText> : null}
      <div className="dashboard-grid">
        <section className="card highlight" aria-labelledby="next-title">
          <h2 id="next-title">Next activity</h2>
          {next ? (
            <>
              <p className="big" dir="auto">
                {next.volunteer_name}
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
        <section className="card">
          <Schedule days={data.schedule} nameOf={(request) => request.volunteer_name} />
        </section>
        <RequestSection
          id="pending-title"
          title="Pending requests"
          requests={data.pending}
          empty="No pending requests."
        />
        <RequestSection
          id="approved-title"
          title="Approved requests"
          requests={data.upcoming}
          empty="No approved requests."
        />
        <RequestSection
          id="completed-title"
          className="card span-2"
          title="Completed activities"
          requests={data.completed.slice(0, COMPLETED_SHOWN)}
          total={data.completed.length}
          empty="No completed activities yet."
        />
      </div>
    </div>
  );
}
