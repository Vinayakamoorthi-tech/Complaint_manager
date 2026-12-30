/**
 * Runtime configuration and canonical constants matching backend enums.
 *
 * When served behind a reverse proxy (e.g. nginx in Docker), requests use the
 * same origin (''). When opened locally on another port or via file://, calls
 * target the Flask backend on http://127.0.0.1:5000.
 */

function resolveApiBase() {
  if (window.APP_CONFIG && typeof window.APP_CONFIG.API_BASE_URL === "string") {
    return window.APP_CONFIG.API_BASE_URL.replace(/\/+$/, "");
  }
  const { protocol, hostname, port } = window.location;
  const isLocal =
    protocol === "file:" || hostname === "localhost" || hostname === "127.0.0.1";
  if (isLocal && port !== "5000") {
    return "http://127.0.0.1:5000";
  }
  return "";
}

export const API_BASE = resolveApiBase();

export const CATEGORIES = [
  "Network",
  "Electrical",
  "Infrastructure",
  "Cleanliness",
  "Other",
];

export const PRIORITIES = ["High", "Medium", "Low"];

export const STATUSES = ["Pending", "Assigned", "In Progress", "Resolved"];

export const DEPARTMENT_DIRECTORY = [
  {
    category: "Network",
    department: "IT Support",
    scope: "Wi-Fi, lab internet, portals, network outages",
  },
  {
    category: "Electrical",
    department: "Electrical Maintenance",
    scope: "Power supply, sockets, lighting, switchboards, fans",
  },
  {
    category: "Infrastructure",
    department: "Civil Maintenance",
    scope: "Furniture, doors, ceilings, stairs, leaks, glass",
  },
  {
    category: "Cleanliness",
    department: "Housekeeping",
    scope: "Washrooms, waste bins, spills, sanitation, grounds",
  },
  {
    category: "Other",
    department: "General Administration",
    scope: "Safety incidents, notices, transport, records",
  },
];

export const SESSION_TOKEN_KEY = "campus_desk_jwt";
export const SESSION_USER_KEY = "campus_desk_user";
