import { useEffect } from "react";
import { ArrowLeft } from "lucide-react";
import { useNavigate } from "react-router-dom";

const SITE_NAME = "VolunteerConnect";

// The page title with an optional back arrow. backTo is where the arrow goes
// when the page was opened directly and there is no earlier page in this tab.
export default function PageHeader({ title, subtitle, backTo, actions, titleDir }) {
  const navigate = useNavigate();

  useEffect(() => {
    document.title = `${title} · ${SITE_NAME}`;
  }, [title]);

  function goBack() {
    // React Router stores the position in this tab's history as idx.
    if (window.history.state?.idx > 0) {
      navigate(-1);
    } else {
      navigate(backTo);
    }
  }

  return (
    <div className="page-header">
      {backTo ? (
        <button type="button" className="icon-button" onClick={goBack} aria-label="Back">
          <ArrowLeft aria-hidden="true" size={22} />
        </button>
      ) : null}
      <div className="page-header-text">
        <h1 tabIndex={-1} dir={titleDir}>
          {title}
        </h1>
        {subtitle ? (
          <p className="lede" dir="auto">
            {subtitle}
          </p>
        ) : null}
      </div>
      {actions ? <div className="page-header-actions">{actions}</div> : null}
    </div>
  );
}
