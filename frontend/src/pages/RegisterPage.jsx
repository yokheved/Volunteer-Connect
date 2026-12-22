import { useCallback, useState } from "react";
import { Link } from "react-router-dom";
import AddressAutocomplete from "../components/AddressAutocomplete";
import AuthLayout from "../components/AuthLayout";
import { ErrorText } from "../components/Messages";
import PageHeader from "../components/PageHeader";
import PasswordField from "../components/PasswordField";
import TextAreaField from "../components/TextAreaField";
import { registerUser } from "../services/authService";
import { joinDisplayName } from "../utils/personName";
import { MIN_TEXT_LENGTH, textTooShort } from "../utils/textRules";

export default function RegisterPage({ onRegistered }) {
  const [form, setForm] = useState({
    firstName: "",
    lastName: "",
    email: "",
    password: "",
    confirm_password: "",
    phone: "",
    address: "",
    google_place_id: "",
    latitude: null,
    longitude: null,
    isClient: true,
    isVolunteer: false,
    about_me: "",
  });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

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

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");

    const roles = [];
    if (form.isClient) roles.push("CLIENT");
    if (form.isVolunteer) roles.push("VOLUNTEER");
    if (roles.length === 0) {
      setError("Select at least one role.");
      return;
    }
    if (form.password !== form.confirm_password) {
      setError("Password and confirmation must match.");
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
      setError(`About Me must be at least ${MIN_TEXT_LENGTH} characters.`);
      return;
    }

    setSubmitting(true);
    try {
      await registerUser({
        ...(form.isVolunteer ? { about_me: form.about_me.trim() } : {}),
        name: joinDisplayName(form.firstName, form.lastName),
        email: form.email,
        password: form.password,
        confirm_password: form.confirm_password,
        phone: form.phone,
        address: form.address,
        google_place_id: form.google_place_id,
        latitude: form.latitude,
        longitude: form.longitude,
        roles,
      });
      onRegistered();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout>
      <PageHeader
        title="Create an account"
        subtitle="Register as a client, a volunteer, or both."
      />
      <form onSubmit={handleSubmit}>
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
          Email
          <input
            name="email"
            type="email"
            value={form.email}
            onChange={updateField}
            autoComplete="email"
            required
          />
        </label>
        <div className="form-grid">
          <PasswordField
            label="Password"
            name="password"
            value={form.password}
            onChange={updateField}
            minLength={8}
            autoComplete="new-password"
            required
          />
          <PasswordField
            label="Confirm password"
            name="confirm_password"
            value={form.confirm_password}
            onChange={updateField}
            minLength={8}
            autoComplete="new-password"
            required
          />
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
          id="register-address"
          value={form.address}
          onChange={(address) => setForm((current) => ({ ...current, address }))}
          onPlaceSelected={handlePlaceSelected}
          onPlaceCleared={handlePlaceCleared}
        />
        <fieldset>
          <legend>I want to</legend>
          <label className="checkbox">
            <input
              name="isClient"
              type="checkbox"
              checked={form.isClient}
              onChange={updateField}
            />
            Get help (client)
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
          <TextAreaField
            label="About Me"
            name="about_me"
            value={form.about_me}
            onChange={updateField}
            placeholder="Your experience, what you like to help with, and anything clients should know."
            hint="It helps match you with suitable requests."
          />
        ) : null}
        {error ? <ErrorText>{error}</ErrorText> : null}
        <button type="submit" className="block" disabled={submitting}>
          {submitting ? "Registering..." : "Register"}
        </button>
      </form>
      <p className="switch">
        Already have an account? <Link to="/login">Log in</Link>
      </p>
    </AuthLayout>
  );
}
