import { useCallback, useState } from "react";
import ClientDashboardPage from "./pages/ClientDashboardPage";
import LoginPage from "./pages/LoginPage";
import MyRequestsPage from "./pages/MyRequestsPage";
import ProfilePage from "./pages/ProfilePage";
import RegisterPage from "./pages/RegisterPage";
import RequestPage from "./pages/RequestPage";
import SearchPage from "./pages/SearchPage";
import VolunteerDashboardPage from "./pages/VolunteerDashboardPage";
import VolunteerProfilePage from "./pages/VolunteerProfilePage";
import { getStoredToken } from "./services/authService";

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

  const showLogin = useCallback(() => {
    setView("login");
  }, []);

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
  );
}

export default App;
