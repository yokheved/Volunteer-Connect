import { useCallback, useEffect, useState } from "react";
import { Pencil } from "lucide-react";
import AddressAutocomplete from "../components/AddressAutocomplete";
import { ErrorText, Notice } from "../components/Messages";
import PageHeader from "../components/PageHeader";
import PasswordField from "../components/PasswordField";
import TextAreaField from "../components/TextAreaField";
import VolunteerAvailability from "../components/VolunteerAvailability";
import VolunteerCategories from "../components/VolunteerCategories";
import {
  getCurrentUser,
  loginUser,
  setStoredToken,
  updateCurrentUser,
} from "../services/authService";
import { joinDisplayName, splitDisplayName } from "../utils/personName";
import { MIN_TEXT_LENGTH, textTooShort } from "../utils/textRules";

function isTokenError(message) {
  return !/current password/i.test(message || "");
}

function profileToForm(profile) {
  const { firstName, lastName } = splitDisplayName(profile.name);
  return {
    firstName,
    lastName,
    phone: profile.phone || "",
    address: profile.address || "",
    google_place_id: profile.google_place_id || "",
    latitude: profile.latitude,
    longitude: profile.longitude,
    isClient: profile.roles.includes("CLIENT"),
    isVolunteer: profile.roles.includes("VOLUNTEER"),
    current_password: "",
    new_password: "",
    confirm_password: "",
    about_me: profile.about_me || "",
    monthly_hours_goal:
      profile.monthly_hours_goal == null ? "" : String(profile.monthly_hours_goal),
  };
}

function roleLabels(roles) {
  const labels = [];
  if (roles.includes("CLIENT")) labels.push("Client");
  if (roles.includes("VOLUNTEER")) labels.push("Volunteer");
  return labels.join(", ");
}

export default function ProfilePage({ onLoggedOut, onProfileSaved }) {
  const [user, setUser] = useState(null);
  const [form, setForm] = useState({
    firstName: "",
    lastName: "",
    phone: "",
    address: "",
    google_place_id: "",
    latitude: null,
    longitude: null,
    isClient: false,
    isVolunteer: false,
    current_password: "",
    new_password: "",
    confirm_password: "",
    about_me: "",
    monthly_hours_goal: "",
  });
  const [mode, setMode] = useState("view");
  const [changingPassword, setChangingPassword] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [submitting, setSubmitting] = useState(false);

  useEffect(() => {
    let cancelled = false;
    getCurrentUser()
      .then((profile) => {
        if (cancelled) return;
        setUser(profile);
        setForm(profileToForm(profile));
      })
      .catch((err) => {
        if (cancelled) return;
        if (err.status === 401 && isTokenError(err.message)) {
          setStoredToken(null);
          onLoggedOut(err.message);
          return;
        }
        setError(err.message);
      });
    return () => {
      cancelled = true;
    };
  }, [onLoggedOut]);

  function updateField(event) {
    const { name, value, type, checked } = event.target;
    setForm((current) => ({
      ...current,
      [name]: type === "checkbox" ? checked : value,
    }));
  }

  const handlePlaceSelected = useCallback((place) => {
    setForm((current) => ({ ...current, ...place }));
  }, []);

  const handlePlaceCleared = useCallback(() => {
    setForm((current) => ({
      ...current,
      google_place_id: "",
      latitude: null,
      longitude: null,
    }));
  }, []);

  function showDetails(profile) {
    setUser(profile);
    setForm(profileToForm(profile));
    setMode("view");
    setChangingPassword(false);
  }

  function startEdit() {
    setError("");
    setNotice("");
    setForm((current) => ({ ...current, current_password: "" }));
    setMode("unlock");
  }

  function cancelEdit() {
    if (user) setForm(profileToForm(user));
    setMode("view");
    setChangingPassword(false);
    setError("");
  }

  function stopPasswordChange() {
    setChangingPassword(false);
    setForm((current) => ({
      ...current,
      new_password: "",
      confirm_password: "",
    }));
  }

  async function unlockEdit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await loginUser({ email: user.email, password: form.current_password });
      setMode("edit");
    } catch (err) {
      setError(err.status === 401 ? "Current password is incorrect." : err.message);
    } finally {
      setSubmitting(false);
    }
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setNotice("");

    const roles = [];
    if (form.isClient) roles.push("CLIENT");
    if (form.isVolunteer) roles.push("VOLUNTEER");
    if (roles.length === 0) {
      setError("Select at least one role.");
      return;
    }
    if (!form.firstName.trim() || !form.lastName.trim()) {
      setError("Enter a first name and a last name.");
      return;
    }
    if (!form.google_place_id) {
      setError("Select an address from the Google suggestions.");
      return;
    }
    if (form.isVolunteer && textTooShort(form.about_me)) {
      setError(`About me must be at least ${MIN_TEXT_LENGTH} characters.`);
      return;
    }
    if (changingPassword) {
      if (!form.new_password || !form.confirm_password) {
        setError("Enter and confirm the new password.");
        return;
      }
      if (form.new_password !== form.confirm_password) {
        setError("New password and confirmation must match.");
        return;
      }
    }

    const payload = {
      current_password: form.current_password,
      name: joinDisplayName(form.firstName, form.lastName),
      phone: form.phone,
      roles,
      address: form.address,
      google_place_id: form.google_place_id,
      latitude: form.latitude,
      longitude: form.longitude,
    };
    if (changingPassword) {
      payload.new_password = form.new_password;
      payload.confirm_password = form.confirm_password;
    }
    if (form.isVolunteer) {
      payload.about_me = form.about_me.trim();
      payload.monthly_hours_goal =
        form.monthly_hours_goal === "" ? null : Number(form.monthly_hours_goal);
    }

    setSubmitting(true);
    try {
      const profile = await updateCurrentUser(payload);
      showDetails(profile);
      onProfileSaved(profile);
      setNotice("Profile saved.");
    } catch (err) {
      if (err.status === 401 && isTokenError(err.message)) {
        setStoredToken(null);
        onLoggedOut(err.message);
        return;
      }
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  const savedVolunteer = !!(user?.roles || []).includes("VOLUNTEER");
  const showVolunteerSections = form.isVolunteer;

  const subtitle = {
    view: "These are your account details.",
    unlock: "Enter your current password to edit your profile.",
    edit: "Update your details and save.",
  }[mode];

  if (!user) {
    return (
      <div className="page">
        <PageHeader title="Your profile" />
        <section className="card">
          {error ? <ErrorText>{error}</ErrorText> : <p className="lede">Loading profile...</p>}
        </section>
      </div>
    );
  }

  return (
    <div className="page">
      <PageHeader
        title="Your profile"
        subtitle={subtitle}
        actions={
          mode === "view" ? (
            <button type="button" onClick={startEdit}>
              <Pencil aria-hidden="true" size={18} />
              Edit profile
            </button>
          ) : null
        }
      />
      {notice ? <Notice>{notice}</Notice> : null}
      <div className={showVolunteerSections ? "profile-layout" : "profile-layout single"}>
        <section className="card" aria-labelledby="account-title">
          <h2 id="account-title">Account</h2>
          {mode === "view" ? (
            <dl className="profile">
              <dt>Email</dt>
              <dd>{user.email}</dd>
              <dt>Name</dt>
              <dd dir="auto">{user.name}</dd>
              <dt>Phone</dt>
              <dd>{user.phone}</dd>
              <dt>Address</dt>
              <dd dir="auto">{user.address}</dd>
              <dt>Roles</dt>
              <dd>{roleLabels(user.roles)}</dd>
              {user.roles.includes("VOLUNTEER") ? (
                <>
                  <dt>About me</dt>
                  <dd dir="auto" className="multiline">
                    {user.about_me || "—"}
                  </dd>
                  <dt>Monthly hours goal</dt>
                  <dd>{user.monthly_hours_goal ?? "—"}</dd>
                </>
              ) : null}
            </dl>
          ) : null}
          {mode === "unlock" ? (
            <form onSubmit={unlockEdit}>
              <PasswordField
                label="Current password"
                name="current_password"
                value={form.current_password}
                onChange={updateField}
                autoComplete="current-password"
                required
              />
              {error ? <ErrorText>{error}</ErrorText> : null}
              <div className="button-row">
                <button type="submit" disabled={submitting}>
                  {submitting ? "Checking..." : "Continue"}
                </button>
                <button type="button" className="secondary" onClick={cancelEdit}>
                  Cancel
                </button>
              </div>
            </form>
          ) : null}
          {mode === "edit" ? (
            <form onSubmit={handleSubmit}>
              <label>
                Email
                <input value={user.email} readOnly />
              </label>
              <div className="form-grid">
                <label>
                  First name
                  <input
                    name="firstName"
                    value={form.firstName}
                    onChange={updateField}
                    autoComplete="given-name"
                    dir="auto"
                    required
                  />
                </label>
                <label>
                  Last name
                  <input
                    name="lastName"
                    value={form.lastName}
                    onChange={updateField}
                    autoComplete="family-name"
                    dir="auto"
                    required
                  />
                </label>
              </div>
              <label>
                Phone
                <input
                  name="phone"
                  type="tel"
                  value={form.phone}
                  onChange={updateField}
                  autoComplete="tel"
                  required
                />
              </label>
              <AddressAutocomplete
                id="profile-address"
                value={form.address}
                onChange={(address) => setForm((current) => ({ ...current, address }))}
                onPlaceSelected={handlePlaceSelected}
                onPlaceCleared={handlePlaceCleared}
              />
              <fieldset>
                <legend>Roles</legend>
                <label className="checkbox">
                  <input
                    name="isClient"
                    type="checkbox"
                    checked={form.isClient}
                    onChange={updateField}
                  />
                  Client
                </label>
                <label className="checkbox">
                  <input
                    name="isVolunteer"
                    type="checkbox"
                    checked={form.isVolunteer}
                    onChange={updateField}
                  />
                  Volunteer
                </label>
              </fieldset>
              {form.isVolunteer ? (
                <>
                  <TextAreaField
                    label="About me"
                    name="about_me"
                    value={form.about_me}
                    onChange={updateField}
                    hint="Required for volunteers."
                  />
                  <label>
                    Monthly hours goal
                    <input
                      name="monthly_hours_goal"
                      type="number"
                      min="1"
                      value={form.monthly_hours_goal}
                      onChange={updateField}
                    />
                  </label>
                </>
              ) : null}
              {changingPassword ? (
                <>
                  <PasswordField
                    label="New password"
                    name="new_password"
                    value={form.new_password}
                    onChange={updateField}
                    minLength={8}
                    autoComplete="new-password"
                    required
                  />
                  <PasswordField
                    label="Confirm new password"
                    name="confirm_password"
                    value={form.confirm_password}
                    onChange={updateField}
                    minLength={8}
                    autoComplete="new-password"
                    required
                  />
                  <div>
                    <button type="button" className="link" onClick={stopPasswordChange}>
                      Keep current password
                    </button>
                  </div>
                </>
              ) : (
                <div>
                  <button
                    type="button"
                    className="secondary"
                    onClick={() => setChangingPassword(true)}
                  >
                    Change password
                  </button>
                </div>
              )}
              {error ? <ErrorText>{error}</ErrorText> : null}
              <div className="button-row">
                <button type="submit" disabled={submitting}>
                  {submitting ? "Saving..." : "Save profile"}
                </button>
                <button type="button" className="secondary" onClick={cancelEdit}>
                  Cancel
                </button>
              </div>
            </form>
          ) : null}
        </section>
        {showVolunteerSections ? (
          <div className="stack">
            <VolunteerCategories
              key={savedVolunteer ? "categories-saved" : "categories-draft"}
              onLoggedOut={onLoggedOut}
              canLoad={savedVolunteer}
            />
            <VolunteerAvailability
              key={savedVolunteer ? "availability-saved" : "availability-draft"}
              onLoggedOut={onLoggedOut}
              canLoad={savedVolunteer}
            />
          </div>
        ) : null}
      </div>
    </div>
  );
}
