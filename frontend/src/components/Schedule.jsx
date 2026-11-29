import { SCHEDULE_DAYS, activityEnd, dayTitle, formatTime } from "../utils/requestTime";

export default function Schedule({ days, nameOf }) {
  return (
    <div className="search-results">
      <h2>Schedule – next {SCHEDULE_DAYS} days</h2>
      {days.length === 0 ? (
        <p className="lede">Nothing scheduled.</p>
      ) : (
        <dl className="schedule">
          {days.map((day) => (
            <div key={day.date} className="schedule-day">
              <dt>{dayTitle(day.date)}</dt>
              {day.items.map((request) => (
                <dd key={request.id}>
                  {request.start_time}–{formatTime(activityEnd(request))} {request.category} ·{" "}
                  {nameOf(request)}
                </dd>
              ))}
            </div>
          ))}
        </dl>
      )}
    </div>
  );
}
