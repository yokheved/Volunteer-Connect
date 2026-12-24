import { useState } from "react";
import { Link } from "react-router-dom";
import AuthLayout from "../components/AuthLayout";
import { ErrorText } from "../components/Messages";
import PageHeader from "../components/PageHeader";
import PasswordField from "../components/PasswordField";
import { loginUser } from "../services/authService";

export default function LoginPage({ onLoggedIn }) {
  const [form, setForm] = useState({ email: "", password: "" });
  const [error, setError] = useState("");
  const [submitting, setSubmitting] = useState(false);

  function updateField(event) {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      await loginUser(form);
      onLoggedIn();
    } catch (err) {
      setError(err.message);
    } finally {
      setSubmitting(false);
    }
  }

  return (
    <AuthLayout>
      <PageHeader title="Log in" subtitle="Use the email and password from your account." />
      <form onSubmit={handleSubmit}>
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
        <PasswordField
          label="Password"
          name="password"
          value={form.password}
          onChange={updateField}
          autoComplete="current-password"
          required
        />
        {error ? <ErrorText>{error}</ErrorText> : null}
        <button type="submit" className="block" disabled={submitting}>
          {submitting ? "Signing in..." : "Log in"}
        </button>
      </form>
      <p className="switch">
        Need an account? <Link to="/register">Register</Link>
      </p>
    </AuthLayout>
  );
}
