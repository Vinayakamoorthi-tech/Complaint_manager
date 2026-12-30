/**
 * Public verified complaint tracking page controller (pages/track.html).
 */

import { apiRequest } from "./api.js";
import {
  formatDateTime,
  hideBanner,
  initHealthIndicator,
  priorityCellHtml,
  renderTimelineHtml,
  showBanner,
  statusBadgeHtml,
} from "./ui.js";

const form = document.getElementById("track-form");
const errorEl = document.getElementById("track-error");
const btn = document.getElementById("track-btn");
const resultSheet = document.getElementById("result-sheet");

async function lookup(complaintId, email) {
  hideBanner(errorEl);
  resultSheet.classList.add("hidden");

  if (!complaintId || !email) {
    showBanner(errorEl, "Enter both your complaint ID and email address.");
    return;
  }

  btn.disabled = true;
  btn.textContent = "Checking…";
  try {
    const data = await apiRequest("/api/complaints/track", {
      query: { complaint_id: complaintId, email },
    });

    document.getElementById("res-id").textContent = data.complaint_id;
    document.getElementById("res-title").textContent = data.title;
    document.getElementById("res-status").innerHTML = statusBadgeHtml(data.status);
    document.getElementById("res-category").textContent = data.category;
    document.getElementById("res-priority").innerHTML = priorityCellHtml(data.priority);
    document.getElementById("res-department").textContent = data.department_name || "—";
    document.getElementById("res-created").textContent = formatDateTime(data.created_at);
    document.getElementById("res-timeline").innerHTML = renderTimelineHtml(data.history);

    resultSheet.classList.remove("hidden");
  } catch (err) {
    showBanner(errorEl, err.message);
  } finally {
    btn.disabled = false;
    btn.textContent = "Check Status";
  }
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  lookup(form.complaint_id.value.trim(), form.email.value.trim().toLowerCase());
});

// Pre-fill and auto-run lookup when coming directly from the filing receipt.
const params = new URLSearchParams(window.location.search);
const presetId = params.get("complaint_id");
const presetEmail = params.get("email");
if (presetId) form.complaint_id.value = presetId;
if (presetEmail) form.email.value = presetEmail;
if (presetId && presetEmail) {
  lookup(presetId.trim(), presetEmail.trim().toLowerCase());
}

initHealthIndicator();
