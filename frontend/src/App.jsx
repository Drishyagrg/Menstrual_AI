import { useEffect, useMemo, useState } from "react";
import "./App.css";
import {
  sendChatMessage,
  getEmotionalState,
  getPredictionSummary,
  saveCycle,
  deleteCycle,
  getMyCycles,
  saveDailyLog as apiSaveDailyLog,
  getDailyLogs,
} from "./api";
import { useAuth } from "./context/AuthContext";
import "./pages/Auth.css";

const LS_KEY = "periodTracker_v3";

// ---------- date helpers ----------
function toISODate(d) {
  return d.toISOString().slice(0, 10);
}
function fromISODate(s) {
  const [y, m, day] = s.split("-").map(Number);
  return new Date(y, m - 1, day);
}
function addDays(date, days) {
  const d = new Date(date);
  d.setDate(d.getDate() + days);
  return d;
}
function formatDate(iso) {
  const d = fromISODate(iso);
  return d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

// ---------- basic stats helpers ----------
function mean(nums) {
  if (!nums.length) return null;
  return nums.reduce((a, b) => a + b, 0) / nums.length;
}
function stdDev(nums) {
  if (nums.length < 2) return null;
  const m = mean(nums);
  const variance = nums.reduce((acc, x) => acc + (x - m) ** 2, 0) / (nums.length - 1);
  return Math.sqrt(variance);
}

const SYMPTOMS = ["Cramps", "Headache", "Bloating", "Acne", "Mood swings", "Fatigue"];

export default function App() {
  const { user, logoutUser } = useAuth();

  // settings
  const [cycleLength, setCycleLength] = useState(28);
  const [periodLength, setPeriodLength] = useState(5);

  // period start history
  const [periodStarts, setPeriodStarts] = useState([]);
  const [newStart, setNewStart] = useState(toISODate(new Date()));

  // daily logs for symptoms + lifestyle
  // { date: "YYYY-MM-DD", symptoms: string[], stress: 0-10, sleepHours: number, activityMins: number, notes: string }
  const [dailyLogs, setDailyLogs] = useState([]);

  // UI tab
  const [tab, setTab] = useState("Log"); // Log | Insights | Recommendations | Chatbot | Emotional

  // Daily form state
  const todayISO = toISODate(new Date());
  const [logDate, setLogDate] = useState(todayISO);
  const [selectedSymptoms, setSelectedSymptoms] = useState([]);
  const [stress, setStress] = useState(5);
  const [sleepHours, setSleepHours] = useState(7);
  const [activityMins, setActivityMins] = useState(30);
  const [notes, setNotes] = useState("");

  // Chatbot state (NEW — upgraded to NLP backend)
  const [chatInput, setChatInput] = useState("");
  const [chatHistory, setChatHistory] = useState([]);
  const [chatLoading, setChatLoading] = useState(false);

  // Emotional state classification (NEW)
  const [emotionalState, setEmotionalState] = useState(null);
  const [emotionalLoading, setEmotionalLoading] = useState(false);

  // Backend prediction (NEW — ensemble model comparison)
  const [backendPrediction, setBackendPrediction] = useState(null);
  const [predictionLoading, setPredictionLoading] = useState(false);

  // ---------- load / save ----------
  // Hydrate from backend DB on mount (logged-in user)
  useEffect(() => {
    async function hydrateFromBackend() {
      try {
        const cyclesRes = await getMyCycles();
        if (cyclesRes.cycles && cyclesRes.cycles.length > 0) {
          const starts = cyclesRes.cycles.map((c) => c.start_date);
          setPeriodStarts((prev) => {
            const merged = new Set([...prev, ...starts]);
            return Array.from(merged);
          });
        }
      } catch (err) {
        console.log("Could not load cycles from backend:", err);
      }

      try {
        const logsRes = await getDailyLogs();
        if (logsRes.daily_logs && logsRes.daily_logs.length > 0) {
          const backendLogs = logsRes.daily_logs.map((l) => ({
            date: l.date,
            symptoms: Array.isArray(l.symptoms) ? l.symptoms : [],
            stress: l.energy ? 10 - l.energy : 5,
            sleepHours: 7,
            activityMins: 30,
            notes: l.notes || "",
          }));
          setDailyLogs((prev) => {
            const existingDates = new Set(prev.map((p) => p.date));
            const newLogs = backendLogs.filter((l) => !existingDates.has(l.date));
            return [...prev, ...newLogs];
          });
        }
      } catch (err) {
        console.log("Could not load daily logs from backend:", err);
      }
    }

    hydrateFromBackend();
  }, []);

  useEffect(() => {
    const raw = localStorage.getItem(LS_KEY);
    if (!raw) return;
    try {
      const saved = JSON.parse(raw);
      if (typeof saved.cycleLength === "number") setCycleLength(saved.cycleLength);
      if (typeof saved.periodLength === "number") setPeriodLength(saved.periodLength);
      if (Array.isArray(saved.periodStarts)) setPeriodStarts(saved.periodStarts);
      if (Array.isArray(saved.dailyLogs)) setDailyLogs(saved.dailyLogs);
    } catch {
      // ignore
    }
  }, []);

  useEffect(() => {
    localStorage.setItem(
      LS_KEY,
      JSON.stringify({ cycleLength, periodLength, periodStarts, dailyLogs })
    );
  }, [cycleLength, periodLength, periodStarts, dailyLogs]);

  // ---------- period logging ----------
  async function addPeriodStart() {
    if (!newStart) return;
    // Save to backend DB
    try {
      await saveCycle({
        start_date: newStart,
        period_length: periodLength,
      });
    } catch (err) {
      console.error("Failed to save cycle to backend:", err);
    }
    setPeriodStarts((prev) => Array.from(new Set([...prev, newStart])));
  }

  async function removeStart(date) {
    // Delete from backend DB
    try {
      await deleteCycle(date);
    } catch (err) {
      console.error("Failed to delete cycle from backend:", err);
    }
    setPeriodStarts((prev) => prev.filter((d) => d !== date));
  }

  const sortedStarts = useMemo(() => {
    return [...periodStarts].sort((a, b) => (a < b ? 1 : -1));
  }, [periodStarts]);

  const lastStart = sortedStarts[0] ?? null;

  // cycle lengths from history (differences between consecutive starts)
  const cycleLengths = useMemo(() => {
    const asc = [...periodStarts].sort(); // oldest -> newest
    const diffs = [];
    for (let i = 1; i < asc.length; i++) {
      const prev = fromISODate(asc[i - 1]);
      const cur = fromISODate(asc[i]);
      const days = Math.round((cur - prev) / (1000 * 60 * 60 * 24));
      if (days > 0 && days < 200) diffs.push(days);
    }
    return diffs;
  }, [periodStarts]);

  const stats = useMemo(() => {
    const avg = mean(cycleLengths);
    const sd = stdDev(cycleLengths);

    // symptom frequency (last 30 logs)
    const recent = [...dailyLogs]
      .sort((a, b) => (a.date < b.date ? 1 : -1))
      .slice(0, 30);

    const counts = Object.fromEntries(SYMPTOMS.map((s) => [s, 0]));
    for (const log of recent) {
      for (const s of log.symptoms || []) {
        if (counts[s] !== undefined) counts[s] += 1;
      }
    }

    // lifestyle averages from recent logs
    const stressVals = recent.map((l) => Number(l.stress)).filter((x) => !Number.isNaN(x));
    const sleepVals = recent.map((l) => Number(l.sleepHours)).filter((x) => !Number.isNaN(x));
    const actVals = recent.map((l) => Number(l.activityMins)).filter((x) => !Number.isNaN(x));

    return {
      avgCycle: avg,
      sdCycle: sd,
      symptomCounts: counts,
      avgStress: mean(stressVals),
      avgSleep: mean(sleepVals),
      avgActivity: mean(actVals),
      recentCount: recent.length,
    };
  }, [cycleLengths, dailyLogs]);

  const predictions = useMemo(() => {
    if (!lastStart) return null;
    const baseCycle = Math.round(stats.avgCycle ?? cycleLength);
    const last = fromISODate(lastStart);
    const nextStart = addDays(last, baseCycle);
    const nextEnd = addDays(nextStart, Math.max(0, periodLength - 1));

    const ovulation = addDays(nextStart, -14);
    const fertileStart = addDays(ovulation, -5);
    const fertileEnd = addDays(ovulation, 1);

    return {
      nextStart: toISODate(nextStart),
      nextEnd: toISODate(nextEnd),
      fertileStart: toISODate(fertileStart),
      fertileEnd: toISODate(fertileEnd),
      baseCycle,
    };
  }, [lastStart, cycleLength, periodLength, stats.avgCycle]);

  // ---------- daily logging ----------
  function toggleSymptom(sym) {
    setSelectedSymptoms((prev) =>
      prev.includes(sym) ? prev.filter((x) => x !== sym) : [...prev, sym]
    );
  }

  async function saveDailyLog() {
    if (!logDate) return;
    const entry = {
      date: logDate,
      symptoms: selectedSymptoms,
      stress: Number(stress),
      sleepHours: Number(sleepHours),
      activityMins: Number(activityMins),
      notes: notes.trim(),
    };

    // Save to backend DB
    try {
      // Map frontend fields to backend DailyLog model fields
      const moodMap = { 0: "happy", 1: "happy", 2: "happy", 3: "neutral", 4: "neutral", 5: "neutral", 6: "low", 7: "irritable", 8: "irritable", 9: "sad", 10: "sad" };
      await apiSaveDailyLog({
        log_date: logDate,
        mood: moodMap[Math.round(Number(stress))] || "neutral",
        energy: Math.max(1, Math.min(10, 10 - Number(stress))),
        intensity: selectedSymptoms.length > 0 ? Math.min(10, selectedSymptoms.length * 2) : 0,
        symptoms: selectedSymptoms,
        notes: notes.trim(),
      });
    } catch (err) {
      console.error("Failed to save daily log to backend:", err);
    }

    setDailyLogs((prev) => {
      const filtered = prev.filter((l) => l.date !== logDate);
      return [...filtered, entry];
    });
  }

  function loadLogForDate(date) {
    const existing = dailyLogs.find((l) => l.date === date);
    if (!existing) {
      setSelectedSymptoms([]);
      setStress(5);
      setSleepHours(7);
      setActivityMins(30);
      setNotes("");
      return;
    }
    setSelectedSymptoms(existing.symptoms || []);
    setStress(existing.stress ?? 5);
    setSleepHours(existing.sleepHours ?? 7);
    setActivityMins(existing.activityMins ?? 30);
    setNotes(existing.notes ?? "");
  }

  useEffect(() => {
    loadLogForDate(logDate);
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [logDate]);

  // ---------- rule-based recommendations (explainable) ----------
  const recommendations = useMemo(() => {
    const tips = [];

    // Use recent averages (from stats)
    const avgStress = stats.avgStress ?? null;
    const avgSleep = stats.avgSleep ?? null;
    const avgActivity = stats.avgActivity ?? null;

    // symptom frequency: “often” = >= 6 times in last 30 logs (you can tweak)
    const crampsOften = (stats.symptomCounts?.["Cramps"] ?? 0) >= 6;
    const fatigueOften = (stats.symptomCounts?.["Fatigue"] ?? 0) >= 6;
    const moodOften = (stats.symptomCounts?.["Mood swings"] ?? 0) >= 6;

    // cycle irregularity: high sd
    const irregular = stats.sdCycle !== null && stats.sdCycle > 5;

    if (avgStress !== null && avgStress >= 7) {
      tips.push({
        title: "Stress reset routine",
        why: `Your average stress is high (≈ ${avgStress.toFixed(1)}/10).`,
        what: "Try 5–10 minutes of breathing (box breathing) or a short walk daily.",
      });
    }

    if (avgSleep !== null && avgSleep < 7) {
      tips.push({
        title: "Sleep support",
        why: `Your average sleep is low (≈ ${avgSleep.toFixed(1)}h).`,
        what: "Aim for a consistent bedtime + reduce screens 30 minutes before sleep.",
      });
    }

    if (avgActivity !== null && avgActivity < 20) {
      tips.push({
        title: "Gentle movement",
        why: `Your average activity is low (≈ ${avgActivity.toFixed(0)} min/day).`,
        what: "Start with 10–20 min light movement (walk/stretch). It can help mood and cramps.",
      });
    }

    if (crampsOften) {
      tips.push({
        title: "Cramps care",
        why: "You logged cramps frequently in recent entries.",
        what: "Try heat pad + hydration + gentle stretching. If pain is severe, consider consulting a professional.",
      });
    }

    if (fatigueOften) {
      tips.push({
        title: "Energy support",
        why: "Fatigue appears often in your logs.",
        what: "Prioritize sleep, balanced meals, and light activity. Track if fatigue spikes before your period.",
      });
    }

    if (moodOften) {
      tips.push({
        title: "Mood support",
        why: "Mood swings appear often in your recent logs.",
        what: "Try journaling, short walks, and regular meals. Notice if mood changes follow sleep/stress patterns.",
      });
    }

    if (irregular) {
      tips.push({
        title: "Cycle pattern check-in",
        why: `Your cycle variability looks higher than usual (SD ≈ ${stats.sdCycle.toFixed(1)} days).`,
        what: "Continue tracking. Big changes can happen with stress, sleep changes, travel, etc.",
      });
    }

    if (tips.length === 0) {
      tips.push({
        title: "Keep going 🌷",
        why: "Not enough strong signals yet.",
        what: "Log symptoms + lifestyle for a few days to unlock more personalized guidance.",
      });
    }

    return tips;
  }, [stats]);

  function clearAll() {
    if (!confirm("Clear all saved data?")) return;
    setPeriodStarts([]);
    setDailyLogs([]);
    setCycleLength(28);
    setPeriodLength(5);
    setChatHistory([]);
    setEmotionalState(null);
    setBackendPrediction(null);
    localStorage.removeItem(LS_KEY);
  }

  // ---------- Chatbot (NLP via backend) ----------
  async function handleChatSend() {
    if (!chatInput.trim()) return;
    const userMsg = chatInput.trim();
    setChatHistory((prev) => [...prev, { role: "user", text: userMsg }]);
    setChatInput("");
    setChatLoading(true);

    try {
      const data = await sendChatMessage(userMsg);
      setChatHistory((prev) => [...prev, { role: "bot", text: data.reply }]);
    } catch (err) {
      setChatHistory((prev) => [
        ...prev,
        { role: "bot", text: `(Offline) ${err.message}. Backend may not be running.` },
      ]);
    } finally {
      setChatLoading(false);
    }
  }

  // ---------- Emotional State Classification ----------
  async function fetchEmotionalState() {
    setEmotionalLoading(true);
    try {
      const data = await getEmotionalState();
      setEmotionalState(data);
    } catch (err) {
      setEmotionalState({ error: err.message });
    } finally {
      setEmotionalLoading(false);
    }
  }

  // ---------- Backend Prediction (Ensemble) ----------
  async function fetchBackendPrediction() {
    setPredictionLoading(true);
    try {
      const data = await getPredictionSummary();
      setBackendPrediction(data);
    } catch (err) {
      setBackendPrediction({ error: err.message });
    } finally {
      setPredictionLoading(false);
    }
  }

  return (
    <div className="wrap">
      {/* User bar */}
      <div className="user-bar">
        <span className="user-bar-info">🌸 Signed in as <b>{user?.username}</b></span>
        <button className="user-bar-logout" onClick={logoutUser}>Sign Out</button>
      </div>

      <header className="header">
        <h1>Period Tracker</h1>
        <p className="sub">Track → understand patterns → get gentle lifestyle support</p>
      </header>

      {/* simple tabs */}
      <div className="tabs">
        {["Log", "Insights", "Recommendations", "Chatbot", "Emotional"].map((t) => (
          <button
            key={t}
            className={`tabBtn ${tab === t ? "tabActive" : ""}`}
            onClick={() => setTab(t)}
          >
            {t}
          </button>
        ))}
      </div>

      {tab === "Log" && (
        <main className="grid">
          <section className="card">
            <h2>Period</h2>

            <div className="row2">
              <input type="date" value={newStart} onChange={(e) => setNewStart(e.target.value)} />
              <button onClick={addPeriodStart}>Add start</button>
            </div>

            {predictions ? (
              <p className="hint">
                Next period (est): <b>{formatDate(predictions.nextStart)}</b> →{" "}
                <b>{formatDate(predictions.nextEnd)}</b>
              </p>
            ) : (
              <p className="hint">Add a period start date to see predictions.</p>
            )}
          </section>

          <section className="card">
            <h2>Daily Check-in</h2>

            <label className="row">
              <span>Date</span>
              <input type="date" value={logDate} onChange={(e) => setLogDate(e.target.value)} />
            </label>

            <div className="pillWrap">
              {SYMPTOMS.map((s) => (
                <button
                  key={s}
                  className={`pill ${selectedSymptoms.includes(s) ? "pillOn" : ""}`}
                  onClick={() => toggleSymptom(s)}
                  type="button"
                >
                  {s}
                </button>
              ))}
            </div>

            <label className="row">
              <span>Stress (0–10)</span>
              <input
                type="number"
                min="0"
                max="10"
                value={stress}
                onChange={(e) => setStress(e.target.value)}
              />
            </label>

            <label className="row">
              <span>Sleep (hours)</span>
              <input
                type="number"
                min="0"
                max="14"
                step="0.5"
                value={sleepHours}
                onChange={(e) => setSleepHours(e.target.value)}
              />
            </label>

            <label className="row">
              <span>Activity (minutes)</span>
              <input
                type="number"
                min="0"
                max="300"
                step="5"
                value={activityMins}
                onChange={(e) => setActivityMins(e.target.value)}
              />
            </label>

            <label className="stack">
              <span>Notes</span>
              <textarea
                className="textarea"
                rows={3}
                value={notes}
                onChange={(e) => setNotes(e.target.value)}
                placeholder="Anything you want to remember..."
              />
            </label>

            <button onClick={saveDailyLog}>Save daily log</button>

            <p className="tiny">
              This is not a medical diagnosis tool. It helps with awareness and lifestyle support.
            </p>
          </section>

          <section className="card">
            <h2>Settings</h2>

            <label className="row">
              <span>Cycle length (days)</span>
              <input
                type="number"
                min="15"
                max="60"
                value={cycleLength}
                onChange={(e) => setCycleLength(Number(e.target.value))}
              />
            </label>

            <label className="row">
              <span>Period length (days)</span>
              <input
                type="number"
                min="2"
                max="10"
                value={periodLength}
                onChange={(e) => setPeriodLength(Number(e.target.value))}
              />
            </label>

            <button className="ghost" onClick={clearAll}>
              Clear all data
            </button>
          </section>
        </main>
      )}

      {tab === "Insights" && (
        <main className="grid">
          <section className="card">
            <h2>Cycle Insights</h2>

            <p className="hint">
              Based on your logged cycles ({cycleLengths.length} cycle gap{cycleLengths.length === 1 ? "" : "s"}):
            </p>

            <div className="pred">
              <div>
                <div className="label">Average cycle length</div>
                <div className="value">
                  {stats.avgCycle ? `${stats.avgCycle.toFixed(1)} days` : "Not enough data"}
                </div>
              </div>

              <div>
                <div className="label">Cycle variability (std dev)</div>
                <div className="value">
                  {stats.sdCycle ? `${stats.sdCycle.toFixed(1)} days` : "Not enough data"}
                </div>
              </div>
            </div>

            <p className="tiny">
              Variability is a simple way to detect changes over time.
            </p>
          </section>

          <section className="card">
            <h2>Symptom Frequency (last {stats.recentCount} daily logs)</h2>
            <ul className="list">
              {SYMPTOMS.map((s) => (
                <li key={s} className="item">
                  <span>{s}</span>
                  <b>{stats.symptomCounts?.[s] ?? 0}</b>
                </li>
              ))}
            </ul>
          </section>

          <section className="card">
            <h2>Lifestyle Averages (recent)</h2>
            <div className="pred">
              <div>
                <div className="label">Stress</div>
                <div className="value">
                  {stats.avgStress != null ? `${stats.avgStress.toFixed(1)}/10` : "No data"}
                </div>
              </div>
              <div>
                <div className="label">Sleep</div>
                <div className="value">
                  {stats.avgSleep != null ? `${stats.avgSleep.toFixed(1)} h` : "No data"}
                </div>
              </div>
              <div>
                <div className="label">Activity</div>
                <div className="value">
                  {stats.avgActivity != null ? `${stats.avgActivity.toFixed(0)} min/day` : "No data"}
                </div>
              </div>
            </div>
          </section>
        </main>
      )}

      {tab === "Recommendations" && (
        <main className="grid">
          <section className="card">
            <h2>Your Lifestyle Support</h2>
            <p className="hint">
              These tips are generated using simple, explainable rules from your patterns.
            </p>

            <div className="recGrid">
              {recommendations.map((r, idx) => (
                <div key={idx} className="recCard">
                  <div className="recTitle">{r.title}</div>
                  <div className="recWhy"><b>Why:</b> {r.why}</div>
                  <div className="recWhat"><b>Try:</b> {r.what}</div>
                </div>
              ))}
            </div>

            <p className="tiny">
              Not medical advice. If symptoms are severe or worsening, consider professional support.
            </p>
          </section>

          {/* Backend Ensemble Prediction (NEW) */}
          <section className="card">
            <h2>ML Model Comparison</h2>
            <p className="hint">
              Predictions from the backend ensemble (Ridge + Random Forest + SVR + EWMA).
            </p>
            <button onClick={fetchBackendPrediction} disabled={predictionLoading}>
              {predictionLoading ? "Loading..." : "Get Ensemble Prediction"}
            </button>

            {backendPrediction && !backendPrediction.error && (
              <div style={{ marginTop: 12 }}>
                <div className="pred">
                  <div>
                    <div className="label">Predicted Cycle Length</div>
                    <div className="value">{backendPrediction.predicted_cycle_length} days</div>
                  </div>
                  <div>
                    <div className="label">Next Period Date</div>
                    <div className="value">{backendPrediction.predicted_next_date}</div>
                  </div>
                </div>

                {backendPrediction.individual_predictions && (
                  <div style={{ marginTop: 12 }}>
                    <div className="label">Individual Model Predictions:</div>
                    {Object.entries(backendPrediction.individual_predictions).map(([name, val]) => (
                      <div key={name} className="item" style={{ marginTop: 4 }}>
                        <span>{name}</span>
                        <b>{typeof val === "number" ? val.toFixed(2) : val} days</b>
                      </div>
                    ))}
                  </div>
                )}

                {backendPrediction.model_comparison && (
                  <div style={{ marginTop: 12 }}>
                    <div className="label">MAE / RMSE Comparison:</div>
                    {Object.entries(backendPrediction.model_comparison).map(([name, m]) => (
                      <div key={name} className="item" style={{ marginTop: 4 }}>
                        <span>{name}</span>
                        <span>MAE: {m.mae} | RMSE: {m.rmse}</span>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
            {backendPrediction?.error && (
              <p className="hint" style={{ color: "#ff4d6d" }}>{backendPrediction.error}</p>
            )}
          </section>
        </main>
      )}

      {tab === "Chatbot" && (
        <main className="grid">
          <section className="card" style={{ gridColumn: "1 / -1" }}>
            <h2>Health Chatbot (NLP-powered)</h2>
            <p className="hint">
              Ask about your cycle, predictions, symptoms, or emotional state.
              Uses TF-IDF + Cosine Similarity for natural language understanding.
            </p>

            <div className="chatBox">
              {chatHistory.length === 0 && (
                <p className="hint">Try: "When is my next period?", "Is my cycle regular?", "What is my emotional state?"</p>
              )}
              {chatHistory.map((msg, idx) => (
                <div key={idx} className={`chatMsg ${msg.role === "user" ? "chatUser" : "chatBot"}`}>
                  <b>{msg.role === "user" ? "You" : "Bot"}:</b> {msg.text}
                </div>
              ))}
              {chatLoading && <div className="chatMsg chatBot"><b>Bot:</b> Thinking...</div>}
            </div>

            <div className="row2" style={{ marginTop: 10 }}>
              <input
                type="text"
                className="chatInput"
                placeholder="Ask me anything..."
                value={chatInput}
                onChange={(e) => setChatInput(e.target.value)}
                onKeyDown={(e) => e.key === "Enter" && handleChatSend()}
                style={{ flex: 1, width: "auto" }}
              />
              <button onClick={handleChatSend} disabled={chatLoading}>Send</button>
            </div>
          </section>
        </main>
      )}

      {tab === "Emotional" && (
        <main className="grid">
          <section className="card">
            <h2>Emotional State Classification</h2>
            <p className="hint">
              Uses Logistic Regression to classify your emotional state as
              <b> stable</b>, <b>irritable</b>, or <b>anxious</b> based on your latest daily log.
            </p>

            <button onClick={fetchEmotionalState} disabled={emotionalLoading}>
              {emotionalLoading ? "Classifying..." : "Classify My Emotional State"}
            </button>

            {emotionalState && !emotionalState.error && (
              <div style={{ marginTop: 14 }}>
                <div className="pred">
                  <div>
                    <div className="label">Predicted State</div>
                    <div className="value" style={{ fontSize: 22 }}>
                      {emotionalState.predicted_state === "stable" && "😊 "}
                      {emotionalState.predicted_state === "irritable" && "😤 "}
                      {emotionalState.predicted_state === "anxious" && "😰 "}
                      {emotionalState.predicted_state}
                    </div>
                  </div>
                  <div>
                    <div className="label">Log Date</div>
                    <div className="value">{emotionalState.log_date}</div>
                  </div>
                </div>

                {emotionalState.confidence && (
                  <div style={{ marginTop: 12 }}>
                    <div className="label">Confidence Scores:</div>
                    {Object.entries(emotionalState.confidence).map(([state, score]) => (
                      <div key={state} className="item" style={{ marginTop: 4 }}>
                        <span>{state}</span>
                        <b>{(score * 100).toFixed(1)}%</b>
                      </div>
                    ))}
                  </div>
                )}

                {emotionalState.inputs && (
                  <div style={{ marginTop: 12 }}>
                    <div className="label">Input Features:</div>
                    <div className="item" style={{ marginTop: 4 }}><span>Mood Score</span><b>{emotionalState.inputs.mood_score}</b></div>
                    <div className="item" style={{ marginTop: 4 }}><span>Energy Level</span><b>{emotionalState.inputs.energy_level}</b></div>
                    <div className="item" style={{ marginTop: 4 }}><span>Symptom Intensity</span><b>{emotionalState.inputs.symptom_intensity}</b></div>
                    <div className="item" style={{ marginTop: 4 }}><span>Cycle Day</span><b>{emotionalState.inputs.cycle_day}</b></div>
                  </div>
                )}
              </div>
            )}
            {emotionalState?.error && (
              <p className="hint" style={{ color: "#ff4d6d" }}>{emotionalState.error}</p>
            )}

            <p className="tiny" style={{ marginTop: 14 }}>
              Classification model: Logistic Regression (multinomial). Log a daily check-in first to get your classification.
            </p>
          </section>
        </main>
      )}

      {/* history stays simple at bottom */}
      <section className="card" style={{ marginTop: 16 }}>
        <h2>Period History</h2>
        {sortedStarts.length === 0 ? (
          <p className="hint">No period starts logged yet.</p>
        ) : (
          <ul className="list">
            {sortedStarts.map((d) => (
              <li key={d} className="item">
                <span>{formatDate(d)}</span>
                <button className="danger" onClick={() => removeStart(d)}>
                  Remove
                </button>
              </li>
            ))}
          </ul>
        )}
      </section>

      <footer className="footer">Built with React + Vite</footer>
    </div>
  );
}
