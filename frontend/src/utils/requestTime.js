// Date and time helpers for volunteering requests. Request dates are "YYYY-MM-DD"
// and start times "HH:MM", both in local time, the same clock as the server.

export const SCHEDULE_DAYS = 14;

export function formatDate(isoDate) {
  const [year, month, day] = isoDate.split("-");
  return `${day}/${month}/${year}`;
}

export function toIsoDate(value) {
  const month = String(value.getMonth() + 1).padStart(2, "0");
  const day = String(value.getDate()).padStart(2, "0");
  return `${value.getFullYear()}-${month}-${day}`;
}

export function activityStart(request) {
  const [year, month, day] = request.date.split("-").map(Number);
  const [hours, minutes] = request.start_time.split(":").map(Number);
  return new Date(year, month - 1, day, hours, minutes);
}

export function activityEnd(request) {
  const end = activityStart(request);
  end.setHours(end.getHours() + request.duration);
  return end;
}

export function formatTime(value) {
  return `${String(value.getHours()).padStart(2, "0")}:${String(value.getMinutes()).padStart(2, "0")}`;
}

export function dayTitle(isoDate) {
  const [year, month, day] = isoDate.split("-").map(Number);
  const weekday = new Date(year, month - 1, day).toLocaleDateString("en-GB", {
    weekday: "short",
  });
  return `${weekday} ${String(day).padStart(2, "0")}/${String(month).padStart(2, "0")}`;
}

export function statusLabel(status) {
  return status.charAt(0) + status.slice(1).toLowerCase();
}

function groupByDate(requests) {
  const groups = [];
  for (const request of requests) {
    const last = groups[groups.length - 1];
    if (last && last.date === request.date) {
      last.items.push(request);
    } else {
      groups.push({ date: request.date, items: [request] });
    }
  }
  return groups;
}

// Splits APPROVED requests from today on into the ones not ended yet (an
// activity in progress is still upcoming) and their schedule for the next days.
export function upcomingAndSchedule(approvedRequests, now = new Date()) {
  const lastScheduleDay = new Date(now);
  lastScheduleDay.setDate(lastScheduleDay.getDate() + SCHEDULE_DAYS - 1);
  const upcoming = approvedRequests.filter((request) => activityEnd(request) > now);
  const schedule = groupByDate(
    upcoming.filter((request) => request.date <= toIsoDate(lastScheduleDay)),
  );
  return { upcoming, schedule };
}
