import { SCHEDULE_DAYS, activityEnd, dayTitle, formatTime } from "../utils/requestTime";

export default function Schedule({ days, nameOf }) {
  return (
    <div className="schedule-block">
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
                  <span className="schedule-time">
                    {request.start_time}–{formatTime(activityEnd(request))}
                  </span>{" "}
                  {request.category} · <span dir="auto">{nameOf(request)}</span>
                </dd>
              ))}
            </div>
          ))}
        </dl>
      )}
    </div>
  );
}
