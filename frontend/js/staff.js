/**
 * Department Staff Workbench controller (pages/staff.html).
 * Strictly scoped to complaints assigned to the logged-in Staff member.
 */

import { apiRequest, clearSession, getSessionUser, getToken } from "./api.js";
import {
  createDrawerController,
  escapeHtml,
  formatDateTime,
  formatShortDate,
  hideBanner,
  priorityCellHtml,
  renderTimelineHtml,
  showBanner,
  showToast,
  statusBadgeHtml,
} from "./ui.js";

const user = getSessionUser();
if (!getToken() || !user || user.role !== "Staff") {
  clearSession();
  window.location.replace("login.html");
  throw new Error("Redirecting to sign in.");
}

document.getElementById("staff-name").textContent = user.name || "Staff";
document.getElementById("staff-dept").textContent = user.department_name || "Department";
document.getElementById("logout-btn").addEventListener("click", () => {
  clearSession();
  window.location.replace("login.html");
});

const errorBanner = document.getElementById("staff-error");
const tbody = document.getElementById("staff-tbody");
const prevBtn = document.getElementById("prev-page-btn");
const nextBtn = document.getElementById("next-page-btn");
const pageInfo = document.getElementById("pagination-info");
const drawerBody = document.getElementById("drawer-body");

const drawer = createDrawerController(
  "staff-drawer",
  "drawer-backdrop",
  "drawer-close-btn"
);

const state = {
  page: 1,
  perPage: 20,
  totalPages: 1,
  statusFilter: "",
  itemsById: new Map(),
};

function handleAuthFailure(err) {
  if (err.status === 401) {
    clearSession();
    window.location.replace("login.html");
    return true;
  }
  return false;
}

async function loadAssigned() {
  hideBanner(errorBanner);
  tbody.innerHTML = `<tr><td colspan="6" class="empty-state">Loading assigned complaints…</td></tr>`;

  try {
    const data = await apiRequest("/api/staff/complaints", {
      auth: true,
      query: {
        page: state.page,
        per_page: state.perPage,
        status: state.statusFilter,
      },
    });

    const items = data.items || [];
    const pg = data.pagination || { page: 1, pages: 1, total: 0, has_prev: false, has_next: false };
    state.totalPages = Math.max(1, pg.pages);
    state.itemsById.clear();
    items.forEach((item) => state.itemsById.set(item.complaint_id, item));

    if (items.length === 0) {
      tbody.innerHTML = `<tr><td colspan="6" class="empty-state">No complaints assigned in this view.</td></tr>`;
    } else {
      tbody.innerHTML = items
        .map(
          (c) => `
          <tr data-complaint-id="${escapeHtml(c.complaint_id)}" tabindex="0">
            <td class="mono" style="font-size: 0.8rem; color: var(--accent); font-weight: 500;">
              ${escapeHtml(c.complaint_id)}
            </td>
            <td>
              <div class="row-title">${escapeHtml(c.title)}</div>
              <div class="row-sub">${escapeHtml(c.location)} · ${escapeHtml(c.student_name)}</div>
            </td>
            <td>${escapeHtml(c.category)}</td>
            <td>${priorityCellHtml(c.priority)}</td>
            <td>${statusBadgeHtml(c.status)}</td>
            <td class="mono" style="font-size: 0.8rem; color: var(--ink-secondary); white-space: nowrap;">
              ${escapeHtml(formatShortDate(c.created_at))}
            </td>
          </tr>`
        )
        .join("");

      tbody.querySelectorAll("tr[data-complaint-id]").forEach((row) => {
        const open = () => openDrawer(state.itemsById.get(row.dataset.complaintId));
        row.addEventListener("click", open);
        row.addEventListener("keydown", (e) => {
          if (e.key === "Enter" || e.key === " ") {
            e.preventDefault();
            open();
          }
        });
      });
    }

    pageInfo.textContent = `Page ${pg.page} of ${Math.max(1, pg.pages)} · ${pg.total} assigned`;
    prevBtn.disabled = !pg.has_prev;
    nextBtn.disabled = !pg.has_next;
  } catch (err) {
    if (!handleAuthFailure(err)) {
      showBanner(errorBanner, err.message);
      tbody.innerHTML = `<tr><td colspan="6" class="empty-state">Unable to load assigned complaints.</td></tr>`;
    }
  }
}

function renderDrawer(c) {
  document.getElementById("drawer-id").textContent = c.complaint_id;
  document.getElementById("drawer-title").textContent = c.title;

  const isResolved = c.status === "Resolved";
  const attachmentHtml = c.image_path
    ? `<div class="attachment-chip">Attachment stored: ${escapeHtml(c.image_path)}</div>`
    : "";

  const statusFormHtml = isResolved
    ? `<div class="banner banner-ok" style="margin-bottom:0;">This complaint is resolved. No further status changes are permitted.</div>`
    : `
      <div id="status-error" class="banner banner-error hidden"></div>
      <form id="status-form" class="form-grid" novalidate>
        <div class="field field-full">
          <label for="new-status">Update Status</label>
          <select id="new-status" class="select">
            <option value="In Progress"${c.status === "In Progress" ? " selected" : ""}>In Progress</option>
            <option value="Resolved">Resolved</option>
          </select>
        </div>
        <div class="field field-full">
          <label for="status-remarks">
            <span>Remarks</span>
            <span id="remarks-hint" class="label-hint">Optional for In Progress · required for Resolved</span>
          </label>
          <textarea id="status-remarks" class="textarea" style="min-height:92px;" placeholder="Describe the action taken or resolution details…"></textarea>
        </div>
        <div class="field-full">
          <button id="status-submit-btn" class="btn btn-primary btn-sm" type="submit">
            Save Status Update
          </button>
        </div>
      </form>`;

  const historySection = Array.isArray(c.history)
    ? `<div class="drawer-section"><h3>History</h3>${renderTimelineHtml(c.history)}</div>`
    : "";

  drawerBody.innerHTML = `
    <div class="drawer-section">
      <div style="display:flex;align-items:center;justify-content:space-between;gap:12px;margin-bottom:14px;">
        ${statusBadgeHtml(c.status)}
        <span class="mono field-help">${escapeHtml(formatDateTime(c.created_at))}</span>
      </div>
      <div class="kv-grid" style="border-top:0;padding-top:0;margin-bottom:14px;">
        <div>
          <div class="kv-label">Category</div>
          <div class="kv-value">${escapeHtml(c.category)}</div>
        </div>
        <div>
          <div class="kv-label">Priority</div>
          <div class="kv-value">${priorityCellHtml(c.priority)}</div>
        </div>
        <div>
          <div class="kv-label">Reported By</div>
          <div class="kv-value">${escapeHtml(c.student_name)}</div>
          <div class="field-help">${escapeHtml(c.student_department)}</div>
        </div>
        <div>
          <div class="kv-label">Location</div>
          <div class="kv-value">${escapeHtml(c.location)}</div>
        </div>
      </div>
      <p class="description-block">${escapeHtml(c.description)}</p>
      ${attachmentHtml}
    </div>

    <div class="drawer-section">
      <h3>Resolution Progress</h3>
      ${statusFormHtml}
    </div>

    ${historySection}
  `;

  if (!isResolved) {
    document.getElementById("status-form").addEventListener("submit", async (e) => {
      e.preventDefault();
      const errEl = document.getElementById("status-error");
      hideBanner(errEl);

      const newStatus = document.getElementById("new-status").value;
      const remarks = document.getElementById("status-remarks").value.trim();
      if (newStatus === "Resolved" && !remarks) {
        showBanner(errEl, "Resolution remarks are required when marking Resolved.");
        return;
      }

      const btn = document.getElementById("status-submit-btn");
      btn.disabled = true;
      try {
        const updated = await apiRequest(
          `/api/staff/complaints/${encodeURIComponent(c.complaint_id)}/status`,
          {
            method: "PUT",
            auth: true,
            body: { status: newStatus, remarks },
          }
        );
        state.itemsById.set(updated.complaint_id, updated);
        renderDrawer(updated);
        await loadAssigned();
        showToast(`Status updated to ${newStatus}.`);
      } catch (err) {
        if (!handleAuthFailure(err)) showBanner(errEl, err.message);
      } finally {
        btn.disabled = false;
      }
    });
  }
}

function openDrawer(complaint) {
  if (!complaint) return;
  renderDrawer(complaint);
  drawer.open();
}

document.querySelectorAll(".tab-btn").forEach((tab) => {
  tab.addEventListener("click", () => {
    document.querySelectorAll(".tab-btn").forEach((t) => t.classList.remove("active"));
    tab.classList.add("active");
    state.statusFilter = tab.dataset.status || "";
    state.page = 1;
    loadAssigned();
  });
});

document.getElementById("refresh-btn").addEventListener("click", loadAssigned);

prevBtn.addEventListener("click", () => {
  if (state.page > 1) {
    state.page -= 1;
    loadAssigned();
  }
});

nextBtn.addEventListener("click", () => {
  if (state.page < state.totalPages) {
    state.page += 1;
    loadAssigned();
  }
});

loadAssigned();
