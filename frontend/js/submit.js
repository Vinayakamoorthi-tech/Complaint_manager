/**
 * Public complaint submission page controller (index.html).
 */

import { apiRequest } from "./api.js";
import { DEPARTMENT_DIRECTORY } from "./config.js";
import {
  escapeHtml,
  formatDateTime,
  formatPercent,
  hideBanner,
  initHealthIndicator,
  priorityCellHtml,
  showBanner,
  showToast,
  statusBadgeHtml,
} from "./ui.js";

const MAX_IMAGE_BYTES = 5 * 1024 * 1024;
const ALLOWED_EXT = new Set(["png", "jpg", "jpeg", "webp"]);
const EMAIL_RE = /^[A-Za-z0-9._%+\-]+@[A-Za-z0-9.\-]+\.[A-Za-z]{2,}$/;

const form = document.getElementById("complaint-form");
const formSheet = document.getElementById("form-sheet");
const receiptSheet = document.getElementById("receipt-sheet");
const formError = document.getElementById("form-error");
const submitBtn = document.getElementById("submit-btn");
const descInput = document.getElementById("description");
const descCounter = document.getElementById("desc-counter");

const fileInput = document.getElementById("image");
const fileDrop = document.getElementById("file-drop");
const fileSelected = document.getElementById("file-selected");
const fileNameEl = document.getElementById("file-name");
const fileRemoveBtn = document.getElementById("file-remove");

let selectedFile = null;

function renderRoutingDirectory() {
  const container = document.getElementById("routing-directory");
  if (!container) return;
  container.innerHTML = DEPARTMENT_DIRECTORY.map(
    (item) => `
      <div class="directory-row">
        <div class="directory-cat">${escapeHtml(item.category)}</div>
        <div class="directory-dept">
          ${escapeHtml(item.department)}
          <span class="directory-scope">${escapeHtml(item.scope)}</span>
        </div>
      </div>`
  ).join("");
}

function setFile(file) {
  hideBanner(formError);
  if (!file) {
    selectedFile = null;
    fileInput.value = "";
    fileSelected.classList.add("hidden");
    fileDrop.classList.remove("hidden");
    return;
  }

  const ext = file.name.includes(".") ? file.name.split(".").pop().toLowerCase() : "";
  if (!ALLOWED_EXT.has(ext)) {
    showBanner(formError, `Unsupported image type '.${ext}'. Use PNG, JPG, JPEG, or WEBP.`);
    fileInput.value = "";
    return;
  }
  if (file.size > MAX_IMAGE_BYTES) {
    showBanner(formError, "Image exceeds the 5 MB upload limit.");
    fileInput.value = "";
    return;
  }

  selectedFile = file;
  const sizeKb = Math.max(1, Math.round(file.size / 1024));
  fileNameEl.textContent = `${file.name} (${sizeKb} KB)`;
  fileDrop.classList.add("hidden");
  fileSelected.classList.remove("hidden");
}

function validateFields(values) {
  if (values.student_name.length < 2) return "Enter your full name (at least 2 characters).";
  if (!EMAIL_RE.test(values.student_email)) return "Enter a valid email address.";
  if (values.student_department.length < 2) return "Enter your academic department.";
  if (values.location.length < 2) return "Enter the campus location of the issue.";
  if (values.title.length < 3) return "Enter a brief summary title (at least 3 characters).";
  if (values.description.length < 5) return "Describe the issue (at least 5 characters).";
  return null;
}

function renderReceipt(data, submittedEmail) {
  document.getElementById("receipt-id").textContent = data.complaint_id;
  document.getElementById("receipt-status").innerHTML = statusBadgeHtml(data.status);
  document.getElementById("receipt-category").textContent = data.predicted_category;
  document.getElementById("receipt-priority").innerHTML = priorityCellHtml(
    data.predicted_priority
  );
  document.getElementById("receipt-department").textContent = data.recommended_department;
  document.getElementById("receipt-time").textContent = formatDateTime(data.created_at);

  const catPct = Math.round((data.category_confidence ?? 0) * 100);
  const priPct = Math.round((data.priority_confidence ?? 0) * 100);

  const catBar = document.getElementById("receipt-cat-bar");
  const priBar = document.getElementById("receipt-pri-bar");
  catBar.style.width = `${catPct}%`;
  priBar.style.width = `${priPct}%`;
  catBar.classList.toggle("low", data.category_confidence < 0.55);
  priBar.classList.toggle("low", data.priority_confidence < 0.55);

  document.getElementById("receipt-cat-conf").textContent =
    `Confidence: ${formatPercent(data.category_confidence)}`;
  document.getElementById("receipt-pri-conf").textContent =
    `Confidence: ${formatPercent(data.priority_confidence)}`;

  const reviewBanner = document.getElementById("receipt-review-note");
  reviewBanner.classList.toggle("hidden", !data.needs_review);

  const imageRow = document.getElementById("receipt-image-row");
  if (data.image_path) {
    document.getElementById("receipt-image").textContent = data.image_path;
    imageRow.classList.remove("hidden");
  } else {
    imageRow.classList.add("hidden");
  }

  const trackParams = new URLSearchParams({
    complaint_id: data.complaint_id,
    email: submittedEmail,
  });
  document.getElementById("track-now-link").href = `pages/track.html?${trackParams.toString()}`;

  formSheet.classList.add("hidden");
  receiptSheet.classList.remove("hidden");
  window.scrollTo({ top: 0, behavior: "smooth" });
}

descInput.addEventListener("input", () => {
  descCounter.textContent = `${descInput.value.length} / 5000`;
});

fileInput.addEventListener("change", () => {
  setFile(fileInput.files?.[0] || null);
});

fileRemoveBtn.addEventListener("click", () => setFile(null));

fileDrop.addEventListener("dragover", (event) => {
  event.preventDefault();
  fileDrop.classList.add("dragover");
});

fileDrop.addEventListener("dragleave", () => {
  fileDrop.classList.remove("dragover");
});

fileDrop.addEventListener("drop", (event) => {
  event.preventDefault();
  fileDrop.classList.remove("dragover");
  const dropped = event.dataTransfer?.files?.[0] || null;
  setFile(dropped);
});

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideBanner(formError);

  const values = {
    student_name: form.student_name.value.trim(),
    student_email: form.student_email.value.trim().toLowerCase(),
    student_department: form.student_department.value.trim(),
    location: form.location.value.trim(),
    title: form.title.value.trim(),
    description: form.description.value.trim(),
  };

  const validationError = validateFields(values);
  if (validationError) {
    showBanner(formError, validationError);
    return;
  }

  let body;
  if (selectedFile) {
    body = new FormData();
    Object.entries(values).forEach(([k, v]) => body.append(k, v));
    body.append("image", selectedFile);
  } else {
    body = values;
  }

  submitBtn.disabled = true;
  submitBtn.textContent = "Submitting…";
  try {
    const result = await apiRequest("/api/complaints", { method: "POST", body });
    renderReceipt(result, values.student_email);
    showToast("Complaint submitted.");
  } catch (err) {
    showBanner(formError, err.message);
  } finally {
    submitBtn.disabled = false;
    submitBtn.textContent = "Submit Report";
  }
});

document.getElementById("copy-id-btn").addEventListener("click", async () => {
  const id = document.getElementById("receipt-id").textContent;
  try {
    await navigator.clipboard.writeText(id);
    showToast("Tracking ID copied.");
  } catch {
    showToast("Could not copy automatically — select the ID manually.", true);
  }
});

document.getElementById("new-report-btn").addEventListener("click", () => {
  form.reset();
  setFile(null);
  descCounter.textContent = "0 / 5000";
  hideBanner(formError);
  receiptSheet.classList.add("hidden");
  formSheet.classList.remove("hidden");
});

renderRoutingDirectory();
initHealthIndicator();
