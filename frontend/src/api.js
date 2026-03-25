/**
 * api.js — FlowCare frontend ↔ Django backend
 * All requests use session cookies + CSRF token.
 */

const API_BASE = import.meta.env.VITE_API_URL || "http://localhost:8000";

/* ── CSRF ──────────────────────────────────────────────── */
function getCookie(name) {
  const val = `; ${document.cookie}`;
  const parts = val.split(`; ${name}=`);
  if (parts.length === 2) return parts.pop().split(";").shift();
  return null;
}

export async function fetchCsrfToken() {
  await fetch(`${API_BASE}/auth/csrf/`, { credentials: "include" });
}
fetchCsrfToken().catch(() => {});

/* ── core fetch ────────────────────────────────────────── */
async function apiFetch(path, options = {}) {
  const url = `${API_BASE}${path}`;
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };
  const csrfToken = getCookie("csrftoken");
  if (csrfToken) headers["X-CSRFToken"] = csrfToken;

  const res = await fetch(url, {
    credentials: "include",
    ...options,
    headers,
  });

  const contentType = res.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    throw new Error(`Server error (${res.status}). Please try again.`);
  }
  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error || data.detail || `Error ${res.status}`);
  }
  return data;
}

/* ── Auth ──────────────────────────────────────────────── */
export async function register(username, email, password, extra = {}) {
  return apiFetch("/auth/register/", {
    method: "POST",
    body: JSON.stringify({ username, email, password, ...extra }),
  });
}
export async function login(email, password) {
  return apiFetch("/auth/login/", {
    method: "POST",
    body: JSON.stringify({ email, password }),
  });
}
export async function logout() {
  return apiFetch("/auth/logout/", { method: "POST" });
}
export async function getMe() {
  return apiFetch("/auth/me/");
}
export async function forgotPassword(email) {
  return apiFetch("/auth/forgot-password/", {
    method: "POST",
    body: JSON.stringify({ email }),
  });
}

export async function resetPassword(uid, token, password) {
  return apiFetch("/auth/reset-password/", {
    method: "POST",
    body: JSON.stringify({ uid, token, password }),
  });
}

/* ── Cycles ────────────────────────────────────────────── */
export async function getMyCycles() {
  return apiFetch("/cycles/my-cycles/");
}
export async function saveCycle(cycleData) {
  return apiFetch("/cycles/add/", {
    method: "POST",
    body: JSON.stringify(cycleData),
  });
}
export async function deleteCycle(start_date) {
  return apiFetch("/cycles/delete/", {
    method: "POST",
    body: JSON.stringify({ start_date }),
  });
}
// Dashboard — all home data in one call
export async function getDashboard() {
  return apiFetch("/cycles/dashboard/");
}
// Chart data — cycle lengths + EWMA series
export async function getChartData() {
  return apiFetch("/cycles/chart-data/");
}

/* ── Daily Log ─────────────────────────────────────────── */
// NOTE: daily-log lives under /cycles/ (not /predictions/)
export async function saveDailyLog(logData) {
  return apiFetch("/cycles/daily-log/", {
    method: "POST",
    body: JSON.stringify(logData),
  });
}
export async function getDailyLogs() {
  return apiFetch("/cycles/daily-log/all/");
}

/* ── Emotional State ───────────────────────────────────── */
// NOTE: emotional-state lives under /cycles/ (not /predictions/)
export async function getEmotionalState() {
  return apiFetch("/cycles/emotional-state/");
}
export async function postEmotionalState(payload) {
  return apiFetch("/cycles/emotional-state/", {
    method: "POST",
    body: JSON.stringify(payload),
  });
}

/* ── Predictions ───────────────────────────────────────── */
export async function getPredictionSummary() {
  return apiFetch("/predictions/summary/");
}
export async function getPredictionHistory() {
  return apiFetch("/predictions/history/");
}

/* ── Reminders ─────────────────────────────────────────── */
export async function getReminders() {
  return apiFetch("/cycles/reminders/");
}
export async function getTodayReminders() {
  return apiFetch("/reminders/today/");
}
export async function dismissReminder(id) {
  return apiFetch("/reminders/dismiss/", {
    method: "POST",
    body: JSON.stringify({ id }),
  });
}
export async function getReminderStatus() {
  return apiFetch("/reminders/status/");
}

/* ── Chatbot ───────────────────────────────────────────── */
export async function sendChatMessage(message) {
  return apiFetch(`/chatbot/chat/?message=${encodeURIComponent(message)}`);
}