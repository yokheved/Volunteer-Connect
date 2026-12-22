import { useEffect, useState } from "react";
import { RotateCcw } from "lucide-react";
import { ErrorText, Notice } from "./Messages";
import { setStoredToken } from "../services/authService";
import {
  ALLOWED_CATEGORIES,
  getMyCategories,
  updateMyCategories,
} from "../services/volunteerService";

export default function VolunteerCategories({ onLoggedOut, canLoad = true }) {
  const [selected, setSelected] = useState([]);
  const [loading, setLoading] = useState(canLoad);
  const [loaded, setLoaded] = useState(!canLoad);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  useEffect(() => {
    let cancelled = false;
    if (!canLoad) {
      return () => {
        cancelled = true;
      };
    }
    getMyCategories()
      .then((data) => {
        if (cancelled) return;
        setSelected(data.categories || []);
        setLoaded(true);
        setLoading(false);
      })
      .catch((err) => {
        if (cancelled) return;
        if (err.status === 401) {
          setStoredToken(null);
          onLoggedOut(err.message);
          return;
        }
        setLoaded(false);
        setError(err.message);
        setLoading(false);
      });
    return () => {
      cancelled = true;
    };
  }, [onLoggedOut, canLoad]);

  function loadCategories() {
    setLoading(true);
    setError("");
    setNotice("");
    getMyCategories()
      .then((data) => {
        setSelected(data.categories || []);
        setLoaded(true);
        setLoading(false);
      })
      .catch((err) => {
        if (err.status === 401) {
          setStoredToken(null);
          onLoggedOut(err.message);
          return;
        }
        setLoaded(false);
        setError(err.message);
        setLoading(false);
      });
  }

  function toggle(category) {
    setSelected((current) =>
      current.includes(category)
        ? current.filter((item) => item !== category)
        : [...current, category],
    );
  }

  async function handleSave(event) {
    event.preventDefault();
    if (!loaded || loading || !canLoad) {
      if (!canLoad) {
        setError("Save your profile with the Volunteer role before saving categories.");
      }
      return;
    }
    setError("");
    setNotice("");
    setSaving(true);
    try {
      const data = await updateMyCategories(selected);
      setSelected(data.categories);
      setNotice("Categories saved.");
    } catch (err) {
      if (err.status === 401) {
        setStoredToken(null);
        onLoggedOut(err.message);
        return;
      }
      setError(err.message);
    } finally {
      setSaving(false);
    }
  }

  if (loading) {
    return (
      <section className="card">
        <h2>Volunteering categories</h2>
        <p className="lede">Loading categories...</p>
      </section>
    );
  }

  if (!loaded) {
    return (
      <section className="card">
        <h2>Volunteering categories</h2>
        <ErrorText>{error || "Categories could not be loaded."}</ErrorText>
        <div className="button-row">
          <button type="button" className="secondary" onClick={loadCategories}>
            <RotateCcw aria-hidden="true" size={18} />
            Try again
          </button>
        </div>
      </section>
    );
  }

  return (
    <section className="card">
      <h2>Volunteering categories</h2>
      <p className="lede">Select the activities you want to help with.</p>
      {!canLoad ? (
        <p className="lede">Save your profile to keep these categories.</p>
      ) : null}
      {notice ? <Notice>{notice}</Notice> : null}
      <form onSubmit={handleSave}>
        <fieldset>
          <legend className="visually-hidden">Categories</legend>
          <div className="choice-grid">
            {ALLOWED_CATEGORIES.map((category) => (
              <label className="checkbox choice" key={category}>
                <input
                  type="checkbox"
                  checked={selected.includes(category)}
                  onChange={() => toggle(category)}
                />
                {category}
              </label>
            ))}
          </div>
        </fieldset>
        {error ? <ErrorText>{error}</ErrorText> : null}
        <div className="button-row">
          <button type="submit" disabled={saving || !canLoad || loading || !loaded}>
            {saving ? "Saving..." : "Save categories"}
          </button>
        </div>
      </form>
    </section>
  );
}
