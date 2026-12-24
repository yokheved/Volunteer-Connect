import { useCallback, useEffect, useState } from "react";
import { Check, ListFilter, Search, X } from "lucide-react";
import { ErrorText } from "../components/Messages";
import PageHeader from "../components/PageHeader";
import { getCurrentUser, setStoredToken } from "../services/authService";
import {
  REQUEST_STATUSES,
  approveRequest,
  listMyRequests,
  rejectRequest,
} from "../services/requestService";

function formatDate(isoDate) {
  const [year, month, day] = isoDate.split("-");
  return `${day}/${month}/${year}`;
}

function statusLabel(status) {
  return status.charAt(0) + status.slice(1).toLowerCase();
}

// Same rule as the server: a request's time has passed once it has started.
function hasStarted(request) {
  const [year, month, day] = request.date.split("-").map(Number);
  const [hours, minutes] = request.start_time.split(":").map(Number);
  return new Date(year, month - 1, day, hours, minutes) <= new Date();
}

function RequestCard({ request, otherName, prefix = "", children }) {
  return (
    <article className="card request-card">
      <h3>
        {prefix}
        <span dir="auto">{otherName}</span>
      </h3>
      <p>
        {request.category} · {formatDate(request.date)} {request.start_time} ·{" "}
        {request.duration}h
      </p>
      <p className="muted" dir="auto">
        {request.location}
      </p>
      <p dir="auto" className="multiline">
        {request.description}
      </p>
      <div className="request-footer">
        <span className={`status status-${request.status.toLowerCase()}`}>
          {statusLabel(request.status)}
        </span>
        {children}
      </div>
    </article>
  );
}

export default function MyRequestsPage({ onLoggedOut, onSearchAgain }) {
  const [roles, setRoles] = useState(null);
  const [requests, setRequests] = useState(null);
  const [statusFilter, setStatusFilter] = useState("");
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
      setRequests(await listMyRequests(statusFilter));
    } catch (err) {
      handleError(err);
    }
  }, [statusFilter, handleError]);

  useEffect(() => {
    getCurrentUser()
      .then((user) => setRoles(user.roles))
      .catch(handleError);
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
    // Reload even after a 409, so the row shows the status the server has now.
    await load();
  }

  const statusFilterField = (
    <label className="inline-field">
      <ListFilter aria-hidden="true" size={18} />
      Status
      <select value={statusFilter} onChange={(event) => setStatusFilter(event.target.value)}>
        <option value="">All</option>
        {REQUEST_STATUSES.map((status) => (
          <option key={status} value={status}>
            {statusLabel(status)}
          </option>
        ))}
      </select>
    </label>
  );

  if (!roles || !requests) {
    return (
      <div className="page">
        <PageHeader title="My requests" backTo="/" />
        <section className="card">
          {error ? <ErrorText>{error}</ErrorText> : <p className="lede">Loading...</p>}
        </section>
      </div>
    );
  }

  const received = requests.filter((request) => request.my_role === "VOLUNTEER");
  const sent = requests.filter((request) => request.my_role === "CLIENT");
  const both = roles.includes("VOLUNTEER") && roles.includes("CLIENT");

  return (
    <div className="page">
      <PageHeader title="My requests" backTo="/" actions={statusFilterField} />
      {error ? <ErrorText>{error}</ErrorText> : null}
      <div className={both ? "dashboard-grid" : "stack"}>
        {roles.includes("VOLUNTEER") ? (
          <section className="stack" aria-labelledby="received-title">
            <h2 id="received-title">
              Requests sent to me <span className="count">{received.length}</span>
            </h2>
            {received.length === 0 ? (
              <p className="lede">No requests.</p>
            ) : (
              received.map((request) => (
                <RequestCard key={request.id} request={request} otherName={request.client_name}>
                  {request.status === "PENDING" ? (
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
                  ) : null}
                </RequestCard>
              ))
            )}
          </section>
        ) : null}

        {roles.includes("CLIENT") ? (
          <section className="stack" aria-labelledby="sent-title">
            <h2 id="sent-title">
              Requests I sent <span className="count">{sent.length}</span>
            </h2>
            {sent.length === 0 ? (
              <p className="lede">No requests.</p>
            ) : (
              sent.map((request) => (
                <RequestCard
                  key={request.id}
                  request={request}
                  otherName={request.volunteer_name}
                  prefix="To: "
                >
                  {request.status === "REJECTED" && !hasStarted(request) ? (
                    <div className="button-row">
                      <button
                        type="button"
                        className="small"
                        onClick={() => onSearchAgain(request)}
                      >
                        <Search aria-hidden="true" size={16} />
                        Search again
                      </button>
                    </div>
                  ) : null}
                </RequestCard>
              ))
            )}
          </section>
        ) : null}
      </div>
    </div>
  );
}
