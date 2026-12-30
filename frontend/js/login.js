/**
 * Admin and Department Staff sign-in controller (pages/login.html).
 * Strictly no student login or registration flows.
 */

import { apiRequest, getSessionUser, getToken, saveSession } from "./api.js";
import { hideBanner, initHealthIndicator, showBanner } from "./ui.js";

const form = document.getElementById("login-form");
const errorEl = document.getElementById("login-error");
const submitBtn = document.getElementById("login-btn");

function redirectForRole(role) {
  if (role === "Admin") {
    window.location.replace("admin.html");
  } else if (role === "Staff") {
    window.location.replace("staff.html");
  }
}

// Skip sign-in if an active session already exists.
const existingToken = getToken();
const existingUser = getSessionUser();
if (existingToken && existingUser?.role) {
  redirectForRole(existingUser.role);
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideBanner(errorEl);

  const email = form.email.value.trim().toLowerCase();
  const password = form.password.value;
  if (!email || !password) {
    showBanner(errorEl, "Enter both email and password.");
    return;
  }

  submitBtn.disabled = true;
  submitBtn.textContent = "Signing in…";
  try {
    const data = await apiRequest("/api/auth/login", {
      method: "POST",
      body: { email, password },
    });
    saveSession(data.access_token, data.user);
    redirectForRole(data.role);
  } catch (err) {
    showBanner(errorEl, err.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Sign In";
  }
});

initHealthIndicator();
