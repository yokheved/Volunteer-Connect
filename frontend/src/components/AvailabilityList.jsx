import { DAY_LABELS } from "../utils/days";

export default function AvailabilityList({ windows }) {
  return (
    <ul className="availability-list">
      {windows.length === 0 ? (
        <li>No availability listed</li>
      ) : (
        windows.map((window) => (
          <li key={`${window.day_of_week}-${window.start_time}-${window.end_time}`}>
            {DAY_LABELS[window.day_of_week] || window.day_of_week} {window.start_time}–
            {window.end_time}
          </li>
        ))
      )}
    </ul>
  );
}
