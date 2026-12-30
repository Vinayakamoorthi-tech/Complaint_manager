/**
 * Thin API client handling JSON/multipart requests, JWT auth headers,
 * and consistent error normalization from Flask JSON responses.
 */

import { API_BASE, SESSION_TOKEN_KEY, SESSION_USER_KEY } from "./config.js";

export class ApiError extends Error {
  constructor(message, status) {
    super(message);
    this.name = "ApiError";
    this.status = status;
  }
}

export function getToken() {
  return sessionStorage.getItem(SESSION_TOKEN_KEY);
}

export function getSessionUser() {
  const raw = sessionStorage.getItem(SESSION_USER_KEY);
  if (!raw) return null;
  try {
    return JSON.parse(raw);
  } catch {
    return null;
  }
}

export function saveSession(accessToken, user) {
  sessionStorage.setItem(SESSION_TOKEN_KEY, accessToken);
  sessionStorage.setItem(SESSION_USER_KEY, JSON.stringify(user));
}

export function clearSession() {
  sessionStorage.removeItem(SESSION_TOKEN_KEY);
  sessionStorage.removeItem(SESSION_USER_KEY);
}

export async function apiRequest(path, options = {}) {
  const { method = "GET", body = undefined, auth = false, query = null } = options;

  let url = `${API_BASE}${path}`;
  if (query && typeof query === "object") {
    const params = new URLSearchParams();
    Object.entries(query).forEach(([key, value]) => {
      if (value !== undefined && value !== null && String(value).trim() !== "") {
        params.set(key, String(value));
      }
    });
    const qs = params.toString();
    if (qs) url += `?${qs}`;
  }

  const headers = {};
  if (auth) {
    const token = getToken();
    if (!token) {
      throw new ApiError("Please sign in to continue.", 401);
    }
    headers.Authorization = `Bearer ${token}`;
  }

  let fetchBody = undefined;
  if (body instanceof FormData) {
    fetchBody = body;
  } else if (body !== undefined) {
    headers["Content-Type"] = "application/json";
    fetchBody = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(url, { method, headers, body: fetchBody });
  } catch {
    throw new ApiError(
      `Cannot reach backend server (${API_BASE || window.location.origin}). Check that Flask is running.`,
      0
    );
  }

  let data = null;
  const contentType = response.headers.get("content-type") || "";
  if (contentType.includes("application/json")) {
    try {
      data = await response.json();
    } catch {
      data = null;
    }
  }

  if (!response.ok) {
    const message =
      (data && (data.error || data.message || data.msg)) ||
      `Request failed with status ${response.status}.`;
    throw new ApiError(message, response.status);
  }

  return data;
}
