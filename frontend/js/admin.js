/**
 * Admin Console controller (pages/admin.html).
 * Analytics, filtering, pagination, AI prediction override, and staff assignment.
 */

import { apiRequest, clearSession, getSessionUser, getToken } from "./api.js";
import { CATEGORIES, PRIORITIES, STATUSES } from "./config.js";
import {
  createDrawerController,
  escapeHtml,
  formatDateTime,
  formatPercent,
  formatShortDate,
  hideBanner,
  priorityCellHtml,
  renderTimelineHtml,
  showBanner,
  showToast,
  statusBadgeHtml,
} from "./ui.js";

const user = getSessionUser();
if (!getToken() || !user || user.role !== "Admin") {
  clearSession();
  window.location.replace("login.html");
  throw new Error("Redirecting to sign in.");
}

document.getElementById("admin-name").textContent = user.name || "Admin";
document.getElementById("logout-btn").addEventListener("click", () => {
  clearSession();
  window.location.replace("login.html");
});

const errorBanner = document.getElementById("admin-error");
const tbody = document.getElementById("complaints-tbody");
const filterCategory = document.getElementById("filter-category");
const filterPriority = document.getElementById("filter-priority");
const filterStatus = document.getElementById("filter-status");
const filterReview = document.getElementById("filter-review");
const prevBtn = document.getElementById("prev-page-btn");
const nextBtn = document.getElementById("next-page-btn");
const pageInfo = document.getElementById("pagination-info");
const drawerBody = document.getElementById("drawer-body");

const drawer = createDrawerController(
  "complaint-drawer",
  "drawer-backdrop",
  "drawer-close-btn"
);

const state = {
  page: 1,
  perPage: 20,
  totalPages: 1,
  activeComplaintId: null,
};

function populateFilterOptions() {
  CATEGORIES.forEach((cat) => {
    filterCategory.insertAdjacentHTML(
      "beforeend",
      `<option value="${escapeHtml(cat)}">${escapeHtml(cat)}</option>`
    );
  });
  PRIORITIES.forEach((pri) => {
    filterPriority.insertAdjacentHTML(
      "beforeend",
      `<option value="${escapeHtml(pri)}">${escapeHtml(pri)}</option>`
    );
  });
  STATUSES.forEach((st) => {
    filterStatus.insertAdjacentHTML(
      "beforeend",
      `<option value="${escapeHtml(st)}">${escapeHtml(st)}</option>`
    );
  });
}

function handleAuthFailure(err) {
  if (err.status === 401) {
    clearSession();
    window.location.replace("login.html");
    return true;
  }
  return false;
}

function renderBars(containerId, statsObj, orderedKeys, total, priorityStyle = false) {
  const container = document.getElementById(containerId);
  const maxVal = Math.max(total || 0, ...orderedKeys.map((k) => statsObj?.[k] || 0), 1);

  container.innerHTML = orderedKeys
    .map((key) => {
      const count = statsObj?.[key] || 0;
      const pct = Math.round((count / maxVal) * 100);
      const cls = priorityStyle ? key.toLowerCase() : "";
      return `
        <div class="bar-row">
          <span>${escapeHtml(key)}</span>
          <div class="bar-track"><div class="bar-fill ${cls}" style="width: ${pct}%;"></div></div>
          <span class="bar-count">${count}</span>
        </div>`;
    })
    .join("");
}

async function loadAnalytics() {
  try {
    const stats = await apiRequest("/api/admin/analytics", { auth: true });
    document.getElementById("stat-total").textContent = stats.total_complaints;
    document.getElementById("stat-pending").textContent = stats.pending_complaints;
    document.getElementById("stat-assigned").textContent = stats.assigned_complaints;
    document.getElementById("stat-in-progress").textContent = stats.in_progress_complaints;
    document.getElementById("stat-resolved").textContent = stats.resolved_complaints;
    document.getElementById("stat-review").textContent = stats.needs_review_complaints;

    renderBars("cat-breakdown", stats.category_statistics, CATEGORIES, stats.total_complaints);
    renderBars(
      "pri-breakdown",
      stats.priority_statistics,
      PRIORITIES,
      stats.total_complaints,
      true
    );
  } catch (err) {
    if (!handleAuthFailure(err)) showBanner(errorBanner, err.message);
  }
}

async function loadComplaints() {
  hideBanner(errorBanner);
  tbody.innerHTML = `<tr><td colspan="7" class="empty-state">Loading complaints…</td></tr>`;

  try {
    const data = await apiRequest("/api/admin/complaints", {
      auth: true,
      query: {
        page: state.page,
        per_page: state.perPage,
        category: filterCategory.value,
        priority: filterPriority.value,
        status: filterStatus.value,
        needs_review: filterReview.checked ? "true" : "",
      },
    });

    const items = data.items || [];
    const pg = data.pagination || { page: 1, pages: 1, total: 0, has_prev: false, has_next: false };
    state.totalPages = Math.max(1, pg.pages);

    if (items.length === 0) {
      tbody.innerHTML = `<tr><td colspan="7" class="empty-state">No complaints match the current filters.</td></tr>`;
    } else {
      tbody.innerHTML = items
        .map((c) => {
          const reviewBadge = c.needs_review
            ? ` <span class="badge badge-review">Review</span>`
            : "";
          return `
            <tr data-complaint-id="${escapeHtml(c.complaint_id)}" tabindex="0">
              <td class="mono" style="font-size: 0.8rem; color: var(--accent); font-weight: 500;">
                ${escapeHtml(c.complaint_id)}
              </td>
              <td>
                <div class="row-title">${escapeHtml(c.title)}</div>
                <div class="row-sub">${escapeHtml(c.location)} · ${escapeHtml(c.student_name)}</div>
              </td>
              <td>
                <div>${escapeHtml(c.category)}${reviewBadge}</div>
                <div class="row-sub mono">${escapeHtml(formatPercent(c.category_confidence))}</div>
              </td>
              <td>
                ${priorityCellHtml(c.priority)}
                <div class="row-sub mono">${escapeHtml(formatPercent(c.priority_confidence))}</div>
              </td>
              <td>${escapeHtml(c.department_name || "—")}</td>
              <td>${statusBadgeHtml(c.status)}</td>
              <td class="mono" style="font-size: 0.8rem; color: var(--ink-secondary); white-space: nowrap;">
                ${escapeHtml(formatShortDate(c.created_at))}
              </td>
            </tr>`;
        })
        .join("");

      tbody.querySelectorAll("tr[data-complaint-id]").forEach((row) => {
        const open = () => openComplaintDetail(row.dataset.complaintId);
        row.addEventListener("click", open);
        row.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            open();
          }
        });
      });
    }

    pageInfo.textContent = `Page ${pg.page} of ${Math.max(1, pg.pages)} · ${pg.total} total`;
    prevBtn.disabled = !pg.has_prev;
    nextBtn.disabled = !pg.has_next;
  } catch (err) {
    if (!handleAuthFailure(err)) {
      showBanner(errorBanner, err.message);
      tbody.innerHTML = `<tr><td colspan="7" class="empty-state">Unable to load complaints.</td></tr>`;
    }
  }
}

function renderDrawerContent(c) {
  document.getElementById("drawer-id").textContent = c.complaint_id;
  document.getElementById("drawer-title").textContent = c.title;

  const reviewBanner = c.needs_review
    ? `<div class="banner banner-warn" style="margin-bottom: 0;">Low-confidence prediction — verify or override below to clear the review flag.</div>`
    : "";

  const attachmentHtml = c.image_path
    ? `<div class="attachment-chip">Attachment stored: ${escapeHtml(c.image_path)}</div>`
    : "";

  const assignmentsHtml =
    Array.isArray(c.assignments) && c.assignments.length > 0
      ? c.assignments
          .map(
            (a) => `
          <div style="display:flex;justify-content:space-between;gap:12px;padding:8px 0;border-bottom:1px solid var(--border-light);font-size:0.85rem;">
            <span><strong>${escapeHtml(a.staff_name || `Staff #${a.staff_id}`)}</strong> <span class="mono field-help">(#${escapeHtml(a.staff_id)})</span></span>
            <span class="mono field-help">${escapeHtml(formatDateTime(a.assigned_at))}</span>
          </div>`
          )
          .join("")
      : `<p class="field-help">Not yet assigned to a staff member.</p>`;

  const catOptions = CATEGORIES.map(
    (cat) =>
      `<option value="${escapeHtml(cat)}"${cat === c.category ? " selected" : ""}>${escapeHtml(cat)}</option>`
  ).join("");
  const priOptions = PRIORITIES.map(
    (pri) =>
      `<option value="${escapeHtml(pri)}"${pri === c.priority ? " selected" : ""}>${escapeHtml(pri)}</option>`
  ).join("");

  drawerBody.innerHTML = `
    ${reviewBanner}
    <div class="drawer-section">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px;">
        ${statusBadgeHtml(c.status)}
        <span class="mono field-help">${escapeHtml(formatDateTime(c.created_at))}</span>
      </div>
      <div class="kv-grid" style="border-top:0;padding-top:0;margin-bottom:14px;">
        <div>
          <div class="kv-label">Student</div>
          <div class="kv-value">${escapeHtml(c.student_name)}</div>
          <div class="field-help">${escapeHtml(c.student_email)}</div>
        </div>
        <div>
          <div class="kv-label">Department / Location</div>
          <div class="kv-value">${escapeHtml(c.student_department)}</div>
          <div class="field-help">${escapeHtml(c.location)}</div>
        </div>
      </div>
      <p class="description-block">${escapeHtml(c.description)}</p>
      ${attachmentHtml}
    </div>

    <div class="drawer-section">
      <h3>Classifier Output</h3>
      <div class="kv-grid" style="border-top:0;padding-top:0;">
        <div>
          <div class="kv-label">Category (${escapeHtml(formatPercent(c.category_confidence))})</div>
          <div class="kv-value">${escapeHtml(c.category)}</div>
          <div class="confidence-bar"><div class="confidence-fill ${c.category_confidence < 0.55 ? "low" : ""}" style="width:${Math.round((c.category_confidence || 0) * 100)}%;"></div></div>
        </div>
        <div>
          <div class="kv-label">Priority (${escapeHtml(formatPercent(c.priority_confidence))})</div>
          <div class="kv-value">${priorityCellHtml(c.priority)}</div>
          <div class="confidence-bar"><div class="confidence-fill ${c.priority_confidence < 0.55 ? "low" : ""}" style="width:${Math.round((c.priority_confidence || 0) * 100)}%;"></div></div>
        </div>
        <div>
          <div class="kv-label">Assigned Department</div>
          <div class="kv-value">${escapeHtml(c.department_name || "—")} <span class="mono field-help">(#${escapeHtml(c.department_id)})</span></div>
        </div>
      </div>
    </div>

    <div class="drawer-section">
      <h3>Override Classification</h3>
      <div id="review-error" class="banner banner-error hidden"></div>
      <form id="review-form" class="form-grid" novalidate>
        <div class="field">
          <label for="rev-category">Category</label>
          <select id="rev-category" class="select">${catOptions}</select>
        </div>
        <div class="field">
          <label for="rev-priority">Priority</label>
          <select id="rev-priority" class="select">${priOptions}</select>
        </div>
        <div class="field field-full">
          <label for="rev-dept-id">
            <span>Department ID</span>
            <span class="label-hint">Optional · leave blank to auto-map from category</span>
          </label>
          <input id="rev-dept-id" class="input mono" type="number" min="1" placeholder="Auto-mapped" />
        </div>
        <div class="field field-full">
          <label for="rev-remarks">Review Remarks</label>
          <input id="rev-remarks" class="input" type="text" placeholder="Reason for override (optional)" />
        </div>
        <div class="field-full">
          <button id="review-submit-btn" class="btn btn-secondary btn-sm" type="submit">
            Save Override
          </button>
        </div>
      </form>
    </div>

    <div class="drawer-section">
      <h3>Assign Department Staff</h3>
      <div style="margin-bottom: 12px;">${assignmentsHtml}</div>
      <div id="assign-error" class="banner banner-error hidden"></div>
      <form id="assign-form" class="form-grid" novalidate>
        <div class="field">
          <label for="assign-staff-id">Staff ID</label>
          <input id="assign-staff-id" class="input mono" type="number" min="1" required placeholder="e.g., 2" />
        </div>
        <div class="field">
          <label for="assign-remarks">Instructions</label>
          <input id="assign-remarks" class="input" type="text" placeholder="Optional note for staff" />
        </div>
        <div class="field-full">
          <span class="field-help" style="display:block;margin-bottom:8px;">
            Must belong to ${escapeHtml(c.department_name || "the complaint's department")}. Override category/department first if needed.
          </span>
          <button id="assign-submit-btn" class="btn btn-primary btn-sm" type="submit">
            Assign Staff
          </button>
        </div>
      </form>
    </div>

    <div class="drawer-section">
      <h3>Audit History</h3>
      ${renderTimelineHtml(c.history)}
    </div>
  `;

  document.getElementById("review-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = document.getElementById("review-error");
    hideBanner(errEl);

    const payload = {
      category: document.getElementById("rev-category").value,
      priority: document.getElementById("rev-priority").value,
    };
    const deptRaw = document.getElementById("rev-dept-id").value.trim();
    if (deptRaw) payload.department_id = Number(deptRaw);
    const remarksRaw = document.getElementById("rev-remarks").value.trim();
    if (remarksRaw) payload.remarks = remarksRaw;

    const btn = document.getElementById("review-submit-btn");
    btn.disabled = true;
    try {
      const updated = await apiRequest(`/api/admin/complaints/${encodeURIComponent(c.complaint_id)}/review`, {
        method: "PUT",
        auth: true,
        body: payload,
      });
      renderDrawerContent(updated);
      await Promise.all([loadAnalytics(), loadComplaints()]);
      showToast("Classification updated.");
    } catch (err) {
      if (!handleAuthFailure(err)) showBanner(errEl, err.message);
    } finally {
      btn.disabled = false;
    }
  });

  document.getElementById("assign-form").addEventListener("submit", async (e) => {
    e.preventDefault();
    const errEl = document.getElementById("assign-error");
    hideBanner(errEl);

    const staffIdRaw = document.getElementById("assign-staff-id").value.trim();
    if (!staffIdRaw || Number(staffIdRaw) < 1) {
      showBanner(errEl, "Enter a valid numeric Staff ID.");
      return;
    }

    const payload = { staff_id: Number(staffIdRaw) };
    const remarksRaw = document.getElementById("assign-remarks").value.trim();
    if (remarksRaw) payload.remarks = remarksRaw;

    const btn = document.getElementById("assign-submit-btn");
    btn.disabled = true;
    try {
      const res = await apiRequest(`/api/admin/complaints/${encodeURIComponent(c.complaint_id)}/assign`, {
        method: "PUT",
        auth: true,
        body: payload,
      });
      renderDrawerContent(res.complaint);
      await Promise.all([loadAnalytics(), loadComplaints()]);
      showToast("Complaint assigned.");
    } catch (err) {
      if (!handleAuthFailure(err)) showBanner(errEl, err.message);
    } finally {
      btn.disabled = false;
    }
  });
}

async function openComplaintDetail(complaintId) {
  state.activeComplaintId = complaintId;
  drawerBody.innerHTML = `<p class="empty-state">Loading complaint…</p>`;
  drawer.open();

  try {
    const detail = await apiRequest(
      `/api/admin/complaints/${encodeURIComponent(complaintId)}`,
      { auth: true }
    );
    renderDrawerContent(detail);
  } catch (err) {
    if (!handleAuthFailure(err)) {
      drawerBody.innerHTML = `<div class="banner banner-error">${escapeHtml(err.message)}</div>`;
    }
  }
}

[filterCategory, filterPriority, filterStatus, filterReview].forEach((el) => {
  el.addEventListener("change", () => {
    state.page = 1;
    loadComplaints();
  });
});

document.getElementById("reset-filters-btn").addEventListener("click", () => {
  filterCategory.value = "";
  filterPriority.value = "";
  filterStatus.value = "";
  filterReview.checked = false;
  state.page = 1;
  loadComplaints();
});

document.getElementById("refresh-btn").addEventListener("click", () => {
  loadAnalytics();
  loadComplaints();
});

prevBtn.addEventListener("click", () => {
  if (state.page > 1) {
    state.page -= 1;
    loadComplaints();
  }
});

nextBtn.addEventListener("click", () => {
  if (state.page < state.totalPages) {
    state.page += 1;
    loadComplaints();
  }
});

populateFilterOptions();
loadAnalytics();
loadComplaints();
