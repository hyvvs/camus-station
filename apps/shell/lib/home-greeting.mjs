// Use the same local time boundaries as native Chat. Keep first paint neutral.
export function homeGreeting(timestamp) {
  if (timestamp == null) return "Welcome";
  const hour = new Date(timestamp).getHours();
  if (hour < 5 || hour >= 22) return "Welcome back";
  if (hour < 12) return "Good morning";
  return hour < 17 ? "Good afternoon" : "Good evening";
}
