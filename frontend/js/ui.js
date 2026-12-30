/**
 * Safe DOM helpers, status/priority badges, date formatting, drawers, and toasts.
 * All dynamic strings rendered into HTML MUST pass through escapeHtml().
 */

import { apiRequest } from "./api.js";

export function escapeHtml(value) {
  return String(value ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

export function formatDateTime(isoString) {
  if (!isoString) return "—";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return escapeHtml(isoString);
  return date.toLocaleString(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
    hour: "2-digit",
    minute: "2-digit",
  });
}

export function formatShortDate(isoString) {
  if (!isoString) return "—";
  const date = new Date(isoString);
  if (Number.isNaN(date.getTime())) return "—";
  return date.toLocaleDateString(undefined, {
    year: "numeric",
    month: "short",
    day: "2-digit",
  });
}

export function formatPercent(score) {
  if (typeof score !== "number" || Number.isNaN(score)) return "—";
  return `${Math.round(score * 100)}%`;
}

export function statusBadgeHtml(status) {
  const safe = escapeHtml(status || "Unknown");
  const key = String(status || "").toLowerCase().replaceAll(" ", "-");
  return `<span class="badge badge-${escapeHtml(key)}">${safe}</span>`;
}

export function priorityCellHtml(priority) {
  const safe = escapeHtml(priority || "—");
  const key = String(priority || "").toLowerCase();
  return `<span class="priority-cell"><span class="priority-dot ${escapeHtml(key)}"></span>${safe}</span>`;
}

export function renderTimelineHtml(history) {
  if (!Array.isArray(history) || history.length === 0) {
    return `<p class="field-help">No history entries recorded yet.</p>`;
  }

  return `<ul class="timeline">${history
    .map((entry) => {
      const transition = entry.old_status
        ? `${escapeHtml(entry.old_status)} → <strong>${escapeHtml(entry.new_status)}</strong>`
        : `<strong>${escapeHtml(entry.new_status)}</strong>`;
      const actor = entry.updated_by_name
        ? `<span class="field-help">by ${escapeHtml(entry.updated_by_name)}</span>`
        : "";
      const remarks = entry.remarks
        ? `<p class="timeline-remarks">${escapeHtml(entry.remarks)}</p>`
        : "";
      return `
        <li class="timeline-item">
          <div class="timeline-head">
            <span>${transition}</span>
            ${actor}
            <span class="timeline-time">${escapeHtml(formatDateTime(entry.updated_at))}</span>
          </div>
          ${remarks}
        </li>`;
    })
    .join("")}</ul>`;
}

export function showBanner(el, message, variant = "error") {
  if (!el) return;
  el.className = `banner banner-${variant}`;
  el.textContent = message;
  el.classList.remove("hidden");
}

export function hideBanner(el) {
  if (!el) return;
  el.textContent = "";
  el.classList.add("hidden");
}

let toastTimer = null;

export function showToast(message, isError = false) {
  let toast = document.getElementById("app-toast");
  if (!toast) {
    toast = document.createElement("div");
    toast.id = "app-toast";
    toast.className = "toast";
    toast.setAttribute("role", "status");
    toast.setAttribute("aria-live", "polite");
    document.body.appendChild(toast);
  }
  toast.textContent = message;
  toast.classList.toggle("error", isError);
  toast.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    toast.classList.remove("show");
  }, 3000);
}

export async function initHealthIndicator() {
  const pill = document.getElementById("health-pill");
  const label = document.getElementById("health-label");
  if (!pill || !label) return;

  try {
    const res = await apiRequest("/api/health");
    if (res && res.models_loaded) {
      pill.className = "health-pill online";
      label.textContent = "API online";
    } else {
      pill.className = "health-pill degraded";
      label.textContent = "Models unloaded";
    }
  } catch {
    pill.className = "health-pill offline";
    label.textContent = "API offline";
  }
}

export function createDrawerController(drawerId, backdropId, closeBtnId) {
  const drawer = document.getElementById(drawerId);
  const backdrop = document.getElementById(backdropId);
  const closeBtn = document.getElementById(closeBtnId);

  function close() {
    drawer?.classList.remove("open");
    backdrop?.classList.remove("open");
    drawer?.setAttribute("aria-hidden", "true");
    document.body.style.overflow = "";
  }

  function open() {
    drawer?.classList.add("open");
    backdrop?.classList.add("open");
    drawer?.setAttribute("aria-hidden", "false");
    document.body.style.overflow = "hidden";
    closeBtn?.focus();
  }

  closeBtn?.addEventListener("click", close);
  backdrop?.addEventListener("click", close);
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && drawer?.classList.contains("open")) {
      close();
    }
  });

  return { open, close };
}
