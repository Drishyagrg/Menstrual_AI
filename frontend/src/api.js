/**
 * API Service — connects React frontend to Django backend.
 * All API calls go through this module.
 */

const API_BASE = "http://localhost:8000";

function getCookie(name) {
  const value = `; ${document.cookie}`;
  const parts = value.split(`; ${name}=`);
  if (parts.length === 2) return parts.pop().split(";").shift();
  return null;
}

// Fetch CSRF cookie from Django (call once on app load)
export async function fetchCsrfToken() {
  await fetch(`${API_BASE}/auth/csrf/`, { credentials: "include" });
}

// Auto-fetch CSRF cookie on module load
fetchCsrfToken().catch(() => {});

async function apiFetch(path, options = {}) {
  const url = `${API_BASE}${path}`;
  const headers = {
    "Content-Type": "application/json",
    ...(options.headers || {}),
  };

  const csrfToken = getCookie("csrftoken");
  if (csrfToken) {
    headers["X-CSRFToken"] = csrfToken;
  }

  const res = await fetch(url, {
    credentials: "include",
    ...options,
    headers,
  });

  // Handle non-JSON responses (e.g. HTML error pages)
  const contentType = res.headers.get("content-type") || "";
  if (!contentType.includes("application/json")) {
    throw new Error(`Unexpected response (${res.status}). Please log in again.`);
  }

  const data = await res.json();
  if (!res.ok) {
    throw new Error(data.error || `API error ${res.status}`);
  }
  return data;
}

// ---------- Auth ----------
export async function register(username, email, password, extra = {}) {
  return apiFetch("/auth/register/", {
    method: "POST",
    body: JSON.stringify({ username, email, password, ...extra }),
  });
}

export async function login(username, password) {
  return apiFetch("/auth/login/", {
    method: "POST",
    body: JSON.stringify({ username, password }),
  });
}

export async function logout() {
  return apiFetch("/auth/logout/", { method: "POST" });
}

export async function getMe() {
  return apiFetch("/auth/me/");
}

// ---------- Cycles ----------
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

// ---------- Predictions ----------
export async function getPredictionSummary() {
  return apiFetch("/predictions/summary/");
}

// ---------- Daily Log ----------
export async function saveDailyLog(logData) {
  return apiFetch("/predictions/daily-log/", {
    method: "POST",
    body: JSON.stringify(logData),
  });
}

export async function getDailyLogs() {
  return apiFetch("/predictions/daily-log/");
}

// ---------- Emotional State ----------
export async function getEmotionalState() {
  return apiFetch("/predictions/emotional-state/");
}

export async function postEmotionalState(emotions, cycleDay, note = "") {
  return apiFetch("/predictions/emotional-state/", {
    method: "POST",
    body: JSON.stringify({ emotions, cycle_day: cycleDay, note }),
  });
}

// ---------- Reminders ----------
export async function getReminderStatus() {
  return apiFetch("/reminders/status/");
}

// ---------- Chatbot ----------
export async function sendChatMessage(message) {
  return apiFetch(`/chatbot/chat/?message=${encodeURIComponent(message)}`);
}
