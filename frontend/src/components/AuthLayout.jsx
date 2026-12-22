import { CalendarDays, HeartHandshake, Sparkles } from "lucide-react";

// Login and registration: the form, with a short welcome panel beside it on wide screens.
export default function AuthLayout({ children }) {
  return (
    <div className="auth-layout">
      <aside className="auth-panel">
        <span className="auth-panel-mark" aria-hidden="true">
          <HeartHandshake size={34} />
        </span>
        <h2>Help is closer than you think.</h2>
        <p>VolunteerConnect brings people who need a hand together with volunteers nearby.</p>
        <ul>
          <li>
            <Sparkles aria-hidden="true" size={20} />
            Smart matching explains why each volunteer fits.
          </li>
          <li>
            <CalendarDays aria-hidden="true" size={20} />
            Volunteers set the times they are free.
          </li>
          <li>
            <HeartHandshake aria-hidden="true" size={20} />
            Track requests and activities in one place.
          </li>
        </ul>
      </aside>
      <section className="card auth-card">{children}</section>
    </div>
  );
}
