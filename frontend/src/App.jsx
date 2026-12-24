import { useCallback, useEffect, useRef, useState } from "react";
import {
  Navigate,
  Outlet,
  Route,
  Routes,
  useLocation,
  useNavigate,
  useParams,
} from "react-router-dom";
import AppHeader from "./components/AppHeader";
import { ErrorText, Notice } from "./components/Messages";
import PageHeader from "./components/PageHeader";
import ClientDashboardPage from "./pages/ClientDashboardPage";
import LoginPage from "./pages/LoginPage";
import MyRequestsPage from "./pages/MyRequestsPage";
import ProfilePage from "./pages/ProfilePage";
import RegisterPage from "./pages/RegisterPage";
import RequestPage from "./pages/RequestPage";
import SearchPage from "./pages/SearchPage";
import VolunteerDashboardPage from "./pages/VolunteerDashboardPage";
import VolunteerProfilePage from "./pages/VolunteerProfilePage";
import {
  getCurrentUser,
  getStoredToken,
  logoutUser,
  setStoredToken,
} from "./services/authService";
import { getVolunteer } from "./services/clientService";

<<<<<<< HEAD
function App() {
  const [view, setView] = useState(getStoredToken() ? "profile" : "login");
  const [selectedVolunteer, setSelectedVolunteer] = useState(null);
  const [selectedVolunteerId, setSelectedVolunteerId] = useState(null);
  const [profileMatch, setProfileMatch] = useState(null);
  const [searchPrefill, setSearchPrefill] = useState(null);
  // The last search (filters and results), so going back shows the same results.
  const [savedSearch, setSavedSearch] = useState(null);
  const [notice, setNotice] = useState("");
  const [noticeIsError, setNoticeIsError] = useState(false);
=======
function Layout({ user, notice, onLogout }) {
  const location = useLocation();
  const firstRender = useRef(true);
>>>>>>> origin/ui-redesign

  // After moving to another page, put focus on its title so screen readers
  // announce the new page. The first load keeps the browser's default focus.
  useEffect(() => {
    if (firstRender.current) {
      firstRender.current = false;
      return;
    }
    window.requestAnimationFrame(() => {
      document.querySelector("main h1")?.focus();
    });
  }, [location.pathname]);

<<<<<<< HEAD
  const showRegister = useCallback(() => {
    setNotice("");
    setNoticeIsError(false);
    setView("register");
  }, []);

  const handleRegistered = useCallback(() => {
    setNotice("Account created. You can log in now.");
    setNoticeIsError(false);
    setView("login");
  }, []);

  const handleLoggedIn = useCallback(() => {
    setNotice("");
    setNoticeIsError(false);
    setView("profile");
  }, []);

  const handleLoggedOut = useCallback((message) => {
    setNotice(message || "");
    setNoticeIsError(Boolean(message));
    setView("login");
  }, []);

  // A fresh search from the profile starts with empty filters.
  const showSearch = useCallback(() => {
    setSearchPrefill(null);
    setSavedSearch(null);
    setNotice("");
    setNoticeIsError(false);
    setView("search");
  }, []);

  // Going back from the request form or a volunteer profile keeps the last search.
  const returnToSearch = useCallback(() => {
    setNotice("");
    setNoticeIsError(false);
    setView("search");
  }, []);

  const showSearchAgain = useCallback((request) => {
    setSearchPrefill(request);
    setSavedSearch(null);
    setNotice("");
    setNoticeIsError(false);
    setView("search");
  }, []);

  const showRequest = useCallback((volunteer) => {
    setSelectedVolunteer(volunteer);
    setNotice("");
    setNoticeIsError(false);
    setView("request");
  }, []);

  const showVolunteerProfile = useCallback((volunteerId, matchInfo) => {
    setSelectedVolunteerId(volunteerId);
    setProfileMatch(matchInfo || null);
    setNotice("");
    setNoticeIsError(false);
    setView("volunteerProfile");
  }, []);

  const showRequests = useCallback(() => {
    setNotice("");
    setNoticeIsError(false);
    setView("requests");
  }, []);

  const showDashboard = useCallback(() => {
    setNotice("");
    setNoticeIsError(false);
    setView("dashboard");
  }, []);

  const showClientDashboard = useCallback(() => {
    setNotice("");
    setNoticeIsError(false);
    setView("clientDashboard");
  }, []);

  const showProfile = useCallback(() => {
    setNotice("");
    setNoticeIsError(false);
    setView("profile");
  }, []);

  return (
    <main>
      <header>
        <p className="brand">VolunteerConnect</p>
      </header>
      {notice ? (
        <p className={noticeIsError ? "error" : "notice"}>{notice}</p>
      ) : null}
      {view === "register" ? (
        <RegisterPage onRegistered={handleRegistered} onShowLogin={showLogin} />
      ) : null}
      {view === "login" ? (
        <LoginPage onLoggedIn={handleLoggedIn} onShowRegister={showRegister} />
      ) : null}
      {view === "profile" ? (
        <ProfilePage
          onLoggedOut={handleLoggedOut}
          onShowSearch={showSearch}
          onShowRequests={showRequests}
          onShowDashboard={showDashboard}
          onShowClientDashboard={showClientDashboard}
        />
      ) : null}
      {view === "dashboard" ? (
        <VolunteerDashboardPage onLoggedOut={handleLoggedOut} onShowProfile={showProfile} />
      ) : null}
      {view === "clientDashboard" ? (
        <ClientDashboardPage onLoggedOut={handleLoggedOut} onShowProfile={showProfile} />
      ) : null}
      {view === "requests" ? (
        <MyRequestsPage
          onLoggedOut={handleLoggedOut}
          onShowProfile={showProfile}
          onSearchAgain={showSearchAgain}
        />
      ) : null}
      {view === "search" ? (
        <SearchPage
          prefill={searchPrefill}
          savedSearch={savedSearch}
          onSearchChange={setSavedSearch}
          onLoggedOut={handleLoggedOut}
          onShowProfile={showProfile}
          onRequestVolunteer={showRequest}
          onViewVolunteer={showVolunteerProfile}
        />
      ) : null}
      {view === "volunteerProfile" && selectedVolunteerId ? (
        <VolunteerProfilePage
          volunteerId={selectedVolunteerId}
          match={profileMatch}
          onLoggedOut={handleLoggedOut}
          onShowSearch={returnToSearch}
          onRequestVolunteer={showRequest}
        />
      ) : null}
      {view === "request" && selectedVolunteer ? (
        <RequestPage
          volunteer={selectedVolunteer}
          prefill={searchPrefill}
          onLoggedOut={handleLoggedOut}
          onShowSearch={returnToSearch}
          onShowRequests={showRequests}
        />
      ) : null}
    </main>
=======
  const loggedIn = Boolean(getStoredToken());

  return (
    <>
      <a className="skip-link" href="#main">
        Skip to main content
      </a>
      <AppHeader roles={loggedIn ? user?.roles || [] : null} onLogout={onLogout} />
      <main id="main" className="container">
        {notice && notice.path === location.pathname ? (
          notice.isError ? (
            <ErrorText>{notice.text}</ErrorText>
          ) : (
            <Notice>{notice.text}</Notice>
          )
        ) : null}
        <Outlet />
      </main>
    </>
  );
}

function RequireAuth() {
  return getStoredToken() ? <Outlet /> : <Navigate to="/login" replace />;
}

function PublicOnly() {
  return getStoredToken() ? <Navigate to="/" replace /> : <Outlet />;
}

function VolunteerProfileRoute({ onLoggedOut }) {
  const { volunteerId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const prefill = location.state?.prefill || null;
  return (
    <VolunteerProfilePage
      volunteerId={Number(volunteerId)}
      onLoggedOut={onLoggedOut}
      onRequestVolunteer={(volunteer) =>
        navigate(`/volunteers/${volunteer.id}/request`, { state: { volunteer, prefill } })
      }
    />
  );
}

// The volunteer comes with the link from search; after a refresh it is loaded again.
function RequestRoute({ onLoggedOut }) {
  const { volunteerId } = useParams();
  const location = useLocation();
  const navigate = useNavigate();
  const passed = location.state?.volunteer;
  const [volunteer, setVolunteer] = useState(
    passed && String(passed.id) === volunteerId ? passed : null,
  );
  const [error, setError] = useState("");

  useEffect(() => {
    if (volunteer) return undefined;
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
        setError(err.status === 404 ? "This volunteer is no longer available." : err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [volunteer, volunteerId, onLoggedOut]);

  if (!volunteer) {
    return (
      <div className="page page--form">
        <PageHeader title="Send a request" backTo="/search" />
        <section className="card">
          {error ? <ErrorText>{error}</ErrorText> : <p className="lede">Loading...</p>}
        </section>
      </div>
    );
  }

  return (
    <RequestPage
      volunteer={volunteer}
      prefill={location.state?.prefill || null}
      onLoggedOut={onLoggedOut}
      onShowSearch={() => navigate("/search")}
      onShowRequests={() => navigate("/requests")}
    />
  );
}

function App() {
  const navigate = useNavigate();
  const location = useLocation();
  const [user, setUser] = useState(null);
  // A message for one page, such as "Account created" on the login page.
  const [notice, setNotice] = useState(null);
  // The last search (filters and results), so going back shows the same results.
  const [savedSearch, setSavedSearch] = useState(null);
  const loadingUser = useRef(false);

  const handleLoggedOut = useCallback(
    (message) => {
      setUser(null);
      setNotice(message ? { text: message, isError: true, path: "/login" } : null);
      navigate("/login", { replace: true });
    },
    [navigate],
  );

  // The header needs the roles; load them once after login or a page refresh.
  useEffect(() => {
    if (!getStoredToken() || user || loadingUser.current) return;
    loadingUser.current = true;
    getCurrentUser()
      .then(setUser)
      .catch((err) => {
        if (err.status === 401) {
          setStoredToken(null);
          handleLoggedOut(err.message);
        }
      })
      .finally(() => {
        loadingUser.current = false;
      });
  }, [location.pathname, user, handleLoggedOut]);

  async function handleLogout() {
    try {
      await logoutUser();
      handleLoggedOut();
    } catch (err) {
      handleLoggedOut(err.message);
    }
  }

  const handleRegistered = useCallback(() => {
    setNotice({ text: "Account created. You can log in now.", isError: false, path: "/login" });
    navigate("/login");
  }, [navigate]);

  const handleLoggedIn = useCallback(() => {
    setNotice(null);
    setSavedSearch(null);
    navigate("/");
  }, [navigate]);

  // A rejected request starts a new search filled in with its details.
  const showSearchAgain = useCallback(
    (request) => {
      setSavedSearch(null);
      navigate("/search", { state: { prefill: request } });
    },
    [navigate],
  );

  const searchPrefill = location.pathname === "/search" ? location.state?.prefill || null : null;

  return (
    <Routes>
      <Route element={<Layout user={user} notice={notice} onLogout={handleLogout} />}>
        <Route element={<PublicOnly />}>
          <Route path="/login" element={<LoginPage onLoggedIn={handleLoggedIn} />} />
          <Route
            path="/register"
            element={<RegisterPage onRegistered={handleRegistered} />}
          />
        </Route>
        <Route element={<RequireAuth />}>
          <Route
            path="/"
            element={<ProfilePage onLoggedOut={handleLoggedOut} onProfileSaved={setUser} />}
          />
          <Route
            path="/dashboard"
            element={<VolunteerDashboardPage onLoggedOut={handleLoggedOut} />}
          />
          <Route path="/client" element={<ClientDashboardPage onLoggedOut={handleLoggedOut} />} />
          <Route
            path="/requests"
            element={
              <MyRequestsPage onLoggedOut={handleLoggedOut} onSearchAgain={showSearchAgain} />
            }
          />
          <Route
            path="/search"
            element={
              <SearchPage
                key={location.key}
                prefill={searchPrefill}
                savedSearch={savedSearch}
                onSearchChange={setSavedSearch}
                onLoggedOut={handleLoggedOut}
                onRequestVolunteer={(volunteer) =>
                  navigate(`/volunteers/${volunteer.id}/request`, {
                    state: { volunteer, prefill: searchPrefill },
                  })
                }
                onViewVolunteer={(volunteerId) =>
                  navigate(`/volunteers/${volunteerId}`, { state: { prefill: searchPrefill } })
                }
              />
            }
          />
          <Route
            path="/volunteers/:volunteerId"
            element={<VolunteerProfileRoute onLoggedOut={handleLoggedOut} />}
          />
          <Route
            path="/volunteers/:volunteerId/request"
            element={<RequestRoute onLoggedOut={handleLoggedOut} />}
          />
        </Route>
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
>>>>>>> origin/ui-redesign
  );
}

export default App;
