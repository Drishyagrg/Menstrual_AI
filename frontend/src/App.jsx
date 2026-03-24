import { useEffect, useMemo, useRef, useState, useCallback } from "react";
import "./App.css";
import {
  sendChatMessage,
  getPredictionSummary,
  saveCycle,
  deleteCycle,
  getMyCycles,
  saveDailyLog as apiSaveDailyLog,
  getDailyLogs,
  getReminders,
  dismissReminder as apiDismissReminder,
} from "./api";
import { useAuth } from "./context/AuthContext";

/* ══════════════════════════════════════════
   CONSTANTS
══════════════════════════════════════════ */
const SYMPTOMS = ["Cramps", "Headache", "Bloating", "Acne", "Mood swings", "Fatigue"];

const MOODS = [
  { val: "happy",     icon: "😊", label: "Great"     },
  { val: "neutral",   icon: "😐", label: "Okay"      },
  { val: "low",       icon: "😔", label: "Low"       },
  { val: "irritable", icon: "😤", label: "Irritable" },
  { val: "sad",       icon: "😢", label: "Sad"       },
];

const PHASE_INFO = {
  menstrual:  { color: "var(--red)",    label: "Period",     icon: "🌸", tip: "Rest up — your body is working hard." },
  follicular: { color: "var(--green)",  label: "Follicular", icon: "🌱", tip: "Energy is rising. Great time for new starts." },
  ovulation:  { color: "var(--amber)",  label: "Ovulation",  icon: "✨", tip: "Peak energy. You may feel your best now." },
  luteal:     { color: "var(--indigo)", label: "Luteal",     icon: "🌙", tip: "Wind down. Good time to reflect and rest." },
};

const QUICK_REPLIES = [
  "When is my next period?",
  "Is my cycle regular?",
  "How are my symptoms?",
  "Do I have PMS?",
  "What's my average cycle?",
];

/* ══════════════════════════════════════════
   DATE HELPERS
══════════════════════════════════════════ */
const toISO      = d => d.toISOString().slice(0, 10);
const fromISO    = s => { const [y, m, d] = s.split("-").map(Number); return new Date(y, m - 1, d); };
const addDays    = (d, n) => { const x = new Date(typeof d === "string" ? fromISO(d) : d); x.setDate(x.getDate() + n); return x; };
const todayISO   = () => toISO(new Date());
const fmtShort   = iso => fromISO(iso).toLocaleDateString(undefined, { month: "short", day: "numeric" });
const fmtFull    = iso => fromISO(iso).toLocaleDateString(undefined, { month: "short", day: "numeric", year: "numeric" });
const daysBetween = (a, b) => Math.round((fromISO(b) - fromISO(a)) / 864e5);

/* ══════════════════════════════════════════
   SUB-COMPONENTS
══════════════════════════════════════════ */

/* ── Toast ── */
function Toast({ msg, type, onClose }) {
  useEffect(() => { const t = setTimeout(onClose, 3200); return () => clearTimeout(t); }, [onClose]);
  return <div className={`flowcare-toast toast-${type}`}>{msg}</div>;
}

/* ── Phase Ring ── */
function PhaseRing({ phase, cycleDay, totalDays = 28 }) {
  const info = PHASE_INFO[phase] || PHASE_INFO.follicular;
  const pct  = Math.min(1, Math.max(0, ((cycleDay || 1) - 1) / totalDays));
  const r = 44, cx = 56, cy = 56, circ = 2 * Math.PI * r;
  return (
    <div style={{ display: "flex", alignItems: "center", gap: 20 }}>
      <svg width={112} height={112} style={{ flexShrink: 0 }}>
        <circle cx={cx} cy={cy} r={r} fill="none" stroke="rgba(180,100,130,0.15)" strokeWidth={9} />
        <circle cx={cx} cy={cy} r={r} fill="none"
          stroke={info.color} strokeWidth={9}
          strokeDasharray={`${circ * pct} ${circ * (1 - pct)}`}
          strokeLinecap="round"
          transform={`rotate(-90 ${cx} ${cy})`}
          style={{ transition: "stroke-dasharray 1s ease" }}
        />
        <text x={cx} y={cy - 7}  textAnchor="middle" fontSize={24}>{info.icon}</text>
        <text x={cx} y={cy + 13} textAnchor="middle" fontSize={11} fill="#b08a9a">
          Day {cycleDay || "–"}
        </text>
      </svg>
      <div>
        <div style={{ fontSize: 20, fontWeight: 800, color: info.color }}>{info.label}</div>
        <div style={{ fontSize: 13, color: "var(--muted)", marginTop: 6, maxWidth: 200, lineHeight: 1.5 }}>{info.tip}</div>
      </div>
    </div>
  );
}

/* ── Countdown Card ── */
function CountdownCard({ label, date, color, icon }) {
  if (!date) return null;
  const diff = daysBetween(todayISO(), date);
  const display = diff === 0 ? "Today" : diff < 0 ? `${Math.abs(diff)}d ago` : `${diff}d`;
  return (
    <div className="countdown-card">
      <div className="countdown-icon">{icon}</div>
      <div className="countdown-days" style={{ color }}>{display}</div>
      <div className="countdown-label">{label}</div>
      <div className="countdown-date">{fmtShort(date)}</div>
    </div>
  );
}

/* ── Stat Box ── */
function StatBox({ label, value, color }) {
  return (
    <div className="stat-box">
      <div className="stat-label">{label}</div>
      <div className="stat-value" style={{ color: color || "#3d2235" }}>{value}</div>
    </div>
  );
}

/* ── Cycle Bar Chart (pure SVG, no deps) ── */
function CycleChart({ lengths, predicted, lowerCI, upperCI, avg, ewma }) {
  if (!lengths || lengths.length === 0) {
    return (
      <div style={{ textAlign: "center", padding: "36px 0", color: "var(--muted)", fontSize: 13 }}>
        Log at least 2 cycle start dates to see your chart.
      </div>
    );
  }

  const allVals = [...lengths, predicted, lowerCI, upperCI].filter(v => v != null && !isNaN(v));
  const maxV    = Math.max(...allVals) + 4;
  const minV    = Math.max(0, Math.min(...allVals) - 4);
  const range   = maxV - minV || 1;
  const H       = 150;
  const barW    = Math.min(32, Math.floor(260 / (lengths.length + 2)));
  const gap     = 8;
  const totalBars = lengths.length + (predicted ? 1 : 0);
  const W       = Math.max(totalBars * (barW + gap), 280);
  const yOf     = v => H - ((v - minV) / range) * H;

  // EWMA polyline
  const ewmaPoints = ewma && ewma.length === lengths.length
    ? ewma.map((v, i) => `${i * (barW + gap) + barW / 2},${yOf(v)}`).join(" ")
    : null;

  return (
    <div className="chart-wrap">
      <svg width={W} height={H + 40} style={{ display: "block" }}>
        <defs>
          <linearGradient id="cg1" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%"   stopColor="#f472b6" />
            <stop offset="100%" stopColor="#9333ea" />
          </linearGradient>
          <linearGradient id="cg2" x1="0" y1="0" x2="0" y2="1">
            <stop offset="0%"   stopColor="#fbbf24" />
            <stop offset="100%" stopColor="#f59e0b" />
          </linearGradient>
        </defs>

        {/* avg dotted line */}
        {avg && (
          <line x1={0} y1={yOf(avg)} x2={W} y2={yOf(avg)}
            stroke="rgba(180,100,130,0.2)" strokeDasharray="5 4" strokeWidth={1} />
        )}

        {/* CI band on predicted bar */}
        {predicted && lowerCI && upperCI && (() => {
          const xi = lengths.length * (barW + gap);
          return (
            <rect x={xi} y={yOf(upperCI)} width={barW} height={yOf(lowerCI) - yOf(upperCI)}
              fill="rgba(251,191,36,0.13)" rx={4} />
          );
        })()}

        {/* history bars */}
        {lengths.map((v, i) => {
          const bh = ((v - minV) / range) * H;
          const x  = i * (barW + gap);
          const y  = H - bh;
          return (
            <g key={i}>
              <rect x={x} y={y} width={barW} height={bh} fill="url(#cg1)" rx={4} opacity={0.8} />
              <text x={x + barW / 2} y={H + 14} textAnchor="middle"
                fill="#c9a8b5" fontSize={9}>{i + 1}</text>
              <text x={x + barW / 2} y={y - 4} textAnchor="middle"
                fill="#6b3d52" fontSize={9}>{v}</text>
            </g>
          );
        })}

        {/* predicted bar */}
        {predicted && (() => {
          const xi = lengths.length * (barW + gap);
          const bh = ((predicted - minV) / range) * H;
          const yi = H - bh;
          return (
            <g>
              <rect x={xi} y={yi} width={barW} height={bh} fill="url(#cg2)" rx={4} opacity={0.9} />
              <text x={xi + barW / 2} y={H + 14} textAnchor="middle"
                fill="rgba(251,191,36,0.65)" fontSize={9}>Next</text>
              <text x={xi + barW / 2} y={yi - 4} textAnchor="middle"
                fill="#fbbf24" fontSize={9} fontWeight="bold">{Math.round(predicted)}</text>
            </g>
          );
        })()}

        {/* EWMA trend line */}
        {ewmaPoints && (
          <polyline points={ewmaPoints} fill="none"
            stroke="rgba(52,211,153,0.7)" strokeWidth={2} strokeLinecap="round" strokeLinejoin="round" />
        )}
      </svg>

      <div className="chart-legend">
        Cycle number → days
        {avg && <span> &nbsp;·&nbsp; Avg: <b style={{ color: "#3d2235" }}>{avg.toFixed(1)} d</b></span>}
        {ewmaPoints && <span> &nbsp;·&nbsp; <span style={{ color: "var(--green)" }}>— trend</span></span>}
        {predicted && lowerCI && upperCI &&
          <span> &nbsp;·&nbsp; Prediction range: <b style={{ color: "var(--amber)" }}>{lowerCI}–{upperCI} d</b></span>}
      </div>
    </div>
  );
}

/* ══════════════════════════════════════════
   MAIN APP
══════════════════════════════════════════ */
export default function App() {
  const { user, logoutUser } = useAuth();

  /* ── cache helpers — keyed by username so different users don't share ── */
  // Plain functions (not hooks) so they can be used in useState lazy initialisers
  const username = user?.username || "guest";
  const cacheKey = useCallback((k) => `flowcare_${username}_${k}`, [username]);
  const saveCache = useCallback((k, v) => {
    try { localStorage.setItem(cacheKey(k), JSON.stringify(v)); } catch { /* storage full */ }
  }, [cacheKey]);
  const loadCache = useCallback((k) => {
    try { const s = localStorage.getItem(cacheKey(k)); return s ? JSON.parse(s) : null; } catch { return null; }
  }, [cacheKey]);

  /* ── state — hydrate from cache immediately so insights don't blank on refresh ── */
  const [tab,          setTab]          = useState("Home");
  const [cycles,       setCycles]       = useState(() => loadCache("cycles") || []);
  const [newStart,     setNewStart]     = useState(todayISO());
  const [flowIntensity,setFlowIntensity]= useState("medium");
  const [dailyLogs,    setDailyLogs]    = useState(() => loadCache("dailyLogs") || []);
  const [logDate,      setLogDate]      = useState(todayISO());
  const [selSymptoms,  setSelSymptoms]  = useState([]);
  const [mood,         setMood]         = useState("neutral");
  const [energy,       setEnergy]       = useState(7);
  const [notes,        setNotes]        = useState("");
  const [chatInput,    setChatInput]    = useState("");
  const [chatHistory,  setChatHistory]  = useState([]);
  const [chatLoading,  setChatLoading]  = useState(false);
  const [prediction,   setPrediction]   = useState(null);
  const [predLoading,  setPredLoading]  = useState(false);
  const [ewmaSeries,   setEwmaSeries]   = useState([]);
  const [emotionResult,setEmotionResult]= useState(null);
  const [reminders,    setReminders]    = useState([]);
  const [loading,      setLoading]      = useState(true);
  const [toast,        setToast]        = useState(null);
  const [confirmClear, setConfirmClear] = useState(false);

  const chatRef = useRef(null);
  const showToast = useCallback((msg, type = "success") => setToast({ msg, type }), []);

  /* ── persist cache whenever data changes ── */
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { if (cycles.length)    saveCache("cycles",    cycles);    }, [cycles]);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  useEffect(() => { if (dailyLogs.length) saveCache("dailyLogs", dailyLogs); }, [dailyLogs]);

  /* ── load on mount — cache is already in state, this syncs with backend ── */
  useEffect(() => {
    async function bootstrap() {
      // Only show full-screen loader if this is the first ever visit (no cache)
      const hasCache = (loadCache("cycles") || []).length > 0 || (loadCache("dailyLogs") || []).length > 0;
      if (!hasCache) setLoading(true);

      // Cycles — backend is authoritative, replace cache
      try {
        const r = await getMyCycles();
        if (Array.isArray(r.cycles)) {
          setCycles(r.cycles);
          saveCache("cycles", r.cycles);
        }
      } catch { /* network error — cached data stays in state */ }

      // Daily logs — normalise and replace cache
      try {
        const r = await getDailyLogs();
        if (Array.isArray(r.daily_logs)) {
          const normalised = r.daily_logs.map(l => ({
            date:     l.date,
            symptoms: Array.isArray(l.symptoms)
              ? l.symptoms
              : Object.keys(l.symptoms || {}).filter(k => l.symptoms[k]),
            mood:     l.mood   || "neutral",
            energy:   typeof l.energy === "number" ? l.energy : 7,
            notes:    l.notes  || "",
          }));
          setDailyLogs(normalised);
          saveCache("dailyLogs", normalised);
        }
      } catch { /* keep cached data */ }

      // Reminders
      try {
        const r = await getReminders();
        if (Array.isArray(r.reminders)) {
          setReminders(r.reminders.filter(rem => !rem.dismissed));
        }
      } catch { /* silent */ }

      setLoading(false);
    }
    bootstrap();
  // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  /* ── auto-scroll chat ── */
  useEffect(() => {
    if (chatRef.current) chatRef.current.scrollTop = chatRef.current.scrollHeight;
  }, [chatHistory, chatLoading]);

  /* ── derived data ── */
  const sortedCycles = useMemo(() =>
    [...cycles].sort((a, b) => a.start_date < b.start_date ? -1 : 1),
    [cycles]);

  const cycleLengths = useMemo(() => {
    const diffs = [];
    for (let i = 1; i < sortedCycles.length; i++) {
      const d = daysBetween(sortedCycles[i - 1].start_date, sortedCycles[i].start_date);
      if (d > 10 && d < 90) diffs.push(d);
    }
    return diffs;
  }, [sortedCycles]);

  const avgCycle = useMemo(() =>
    cycleLengths.length
      ? cycleLengths.reduce((a, b) => a + b, 0) / cycleLengths.length
      : null,
    [cycleLengths]);

  const cycleStdDev = useMemo(() => {
    if (cycleLengths.length < 2 || avgCycle === null) return null;
    const variance = cycleLengths.reduce((a, x) => a + (x - avgCycle) ** 2, 0) / (cycleLengths.length - 1);
    return Math.sqrt(variance);
  }, [cycleLengths, avgCycle]);

  const lastCycle  = sortedCycles[sortedCycles.length - 1] || null;

  // Local (simple) prediction as fallback when no backend prediction yet
  const localNextDate = useMemo(() => {
    if (!lastCycle || !avgCycle) return null;
    return toISO(addDays(lastCycle.start_date, Math.round(avgCycle)));
  }, [lastCycle, avgCycle]);

  const nextPeriodDate = prediction?.predicted_next_start_date || localNextDate;
  const ovulationDate  = nextPeriodDate ? toISO(addDays(nextPeriodDate, -14)) : null;
  const pmsStartDate   = nextPeriodDate ? toISO(addDays(nextPeriodDate, -7))  : null;

  const inPMS = pmsStartDate && nextPeriodDate
    ? daysBetween(pmsStartDate, todayISO()) >= 0 && daysBetween(todayISO(), nextPeriodDate) >= 0
    : false;

  // Current cycle phase (local fallback)
  const { phase, cycleDay } = useMemo(() => {
    if (prediction?.current_phase) {
      return { phase: prediction.current_phase, cycleDay: prediction.current_cycle_day };
    }
    if (!lastCycle) return { phase: null, cycleDay: null };
    const d = daysBetween(lastCycle.start_date, todayISO()) + 1;
    const phase = d <= 5 ? "menstrual" : d <= 13 ? "follicular" : d <= 16 ? "ovulation" : "luteal";
    return { phase, cycleDay: d };
  }, [prediction, lastCycle]);

  // Symptom frequency (last 30 logs)
  const symptomFreq = useMemo(() => {
    const counts = Object.fromEntries(SYMPTOMS.map(s => [s, 0]));
    dailyLogs.slice(-30).forEach(l => (l.symptoms || []).forEach(s => {
      if (s in counts) counts[s]++;
    }));
    return counts;
  }, [dailyLogs]);
  const maxFreq = Math.max(...Object.values(symptomFreq), 1);

  // Average energy from recent logs
  const avgEnergy = useMemo(() => {
    const recent = dailyLogs.slice(-30);
    if (!recent.length) return null;
    return recent.reduce((a, l) => a + (l.energy || 7), 0) / recent.length;
  }, [dailyLogs]);

  /* ── load log form when date changes ── */
  useEffect(() => {
    const ex = dailyLogs.find(l => l.date === logDate);
    if (ex) {
      setSelSymptoms(ex.symptoms || []);
      setMood(ex.mood || "neutral");
      setEnergy(typeof ex.energy === "number" ? ex.energy : 7);
      setNotes(ex.notes || "");
    } else {
      setSelSymptoms([]); setMood("neutral"); setEnergy(7); setNotes("");
    }
  }, [logDate, dailyLogs]);

  /* ── handlers ── */
  async function addCycle() {
    if (!newStart) return;
    try {
      const r = await saveCycle({ start_date: newStart, period_length: 5, flow_intensity: flowIntensity });
      const newC = r.cycle || { id: Date.now(), start_date: newStart, flow_intensity: flowIntensity };
      setCycles(prev => [...prev.filter(c => c.start_date !== newStart), newC]);
      showToast("Period logged ✓");
    } catch (e) {
      showToast(e.message || "Failed to save", "error");
    }
  }

  async function removeCycle(startDate) {
    try {
      await deleteCycle(startDate);
      setCycles(prev => prev.filter(c => c.start_date !== startDate));
      showToast("Removed");
    } catch {
      showToast("Failed to remove", "error");
    }
  }

  async function saveLog() {
    if (!logDate) return;
    try {
      // Map mood → energy: backend DailyLog expects: log_date, mood, energy (1-10), intensity, symptoms[], notes
      const r = await apiSaveDailyLog({
        log_date:  logDate,
        mood,
        energy,
        intensity: selSymptoms.length > 0 ? Math.min(10, selSymptoms.length * 2) : 0,
        symptoms:  selSymptoms,
        notes,
      });
      setDailyLogs(prev => [...prev.filter(l => l.date !== logDate),
        { date: logDate, symptoms: selSymptoms, mood, energy, notes }]);
      // Backend returns emotional_state classification inline with daily log save
      if (r.emotional_state?.classification) setEmotionResult(r.emotional_state);
      const emailStatus = r.email_status?.status;
      if (emailStatus === "sent") {
        showToast("Check-in saved ✓ Email sent ✓");
      } else {
        showToast("Check-in saved ✓");
      }
    } catch (e) {
      showToast(e.message || "Failed to save", "error");
    }
  }

  async function fetchPrediction() {
    setPredLoading(true);
    try {
      const r = await getPredictionSummary();
      setPrediction(r);
      // Backend returns ewma_series inside prediction summary
      if (r.ewma_series?.length) setEwmaSeries(r.ewma_series);
      showToast("Prediction updated ✓");
    } catch (e) {
      showToast(e.message || "Need more data — log more cycles", "error");
    } finally {
      setPredLoading(false);
    }
  }

  async function sendChat() {
    const msg = chatInput.trim();
    if (!msg || chatLoading) return;
    setChatHistory(p => [...p, { role: "user", text: msg }]);
    setChatInput("");
    setChatLoading(true);
    try {
      const r = await sendChatMessage(msg);
      setChatHistory(p => [...p, { role: "bot", text: r.reply }]);
    } catch {
      setChatHistory(p => [...p, { role: "bot", text: "I couldn't reach the server. Please try again." }]);
    } finally {
      setChatLoading(false);
    }
  }

  async function dismissReminder(id) {
    try {
      await apiDismissReminder(id);
      setReminders(p => p.filter(r => r.id !== id));
    } catch { /* silent */ }
  }

  function clearAll() {
    setCycles([]); setDailyLogs([]); setPrediction(null);
    setChatHistory([]); setEmotionResult(null); setReminders([]);
    setConfirmClear(false);
    // Also wipe the localStorage cache so insights don't reload stale data
    try {
      localStorage.removeItem(cacheKey("cycles"));
      localStorage.removeItem(cacheKey("dailyLogs"));
    } catch { /* ignore */ }
    showToast("Data cleared");
  }

  /* ── personalized tips ── */
  const tips = useMemo(() => {
    const list = [];
    if ((symptomFreq["Cramps"] || 0) >= 4)
      list.push({ icon: "🌡️", title: "Cramp relief", body: "You've had cramps a few times recently. A warm compress and light stretching can ease discomfort." });
    if ((symptomFreq["Fatigue"] || 0) >= 4 || (avgEnergy !== null && avgEnergy < 5))
      list.push({ icon: "🛏️", title: "Rest & recharge", body: "Your energy has been low lately. Consistent sleep and iron-rich foods can make a real difference." });
    if ((symptomFreq["Mood swings"] || 0) >= 4)
      list.push({ icon: "🧘", title: "Mood support", body: "You've noticed mood shifts recently. Journaling or a short walk can help you process feelings." });
    if ((symptomFreq["Headache"] || 0) >= 3)
      list.push({ icon: "💧", title: "Stay hydrated", body: "Headaches often improve with consistent hydration throughout the day." });
    if ((symptomFreq["Bloating"] || 0) >= 3)
      list.push({ icon: "🥗", title: "Reduce bloating", body: "Bloating is common around your period. Reducing salt and gentle movement can help." });
    if (cycleStdDev !== null && cycleStdDev > 5)
      list.push({ icon: "📅", title: "Cycle variation", body: "Your cycle length shows some variation. Factors like stress, sleep, and diet can all play a role." });
    if (list.length === 0)
      list.push({ icon: "🌷", title: "Looking good", body: "No strong patterns yet. Keep logging daily check-ins to unlock personalized guidance." });
    return list;
  }, [symptomFreq, avgEnergy, cycleStdDev]);

  /* ══════════════════════════════════════════
     RENDER
  ══════════════════════════════════════════ */
  if (loading) {
    return (
      <div className="flowcare-loading">
        <div className="flowcare-spinner" />
        <span style={{ color: "var(--muted)", fontSize: 14 }}>Loading your data…</span>
      </div>
    );
  }

  return (
    <div className="flowcare-wrap">
      {/* ── toast ── */}
      {toast && <Toast msg={toast.msg} type={toast.type} onClose={() => setToast(null)} />}

      {/* ── confirm clear modal ── */}
      {confirmClear && (
        <div className="flowcare-overlay">
          <div className="flowcare-modal">
            <div style={{ fontSize: 36, marginBottom: 12 }}>⚠️</div>
            <div style={{ fontSize: 17, fontWeight: 700, marginBottom: 10 }}>Clear all data?</div>
            <div style={{ fontSize: 13, color: "var(--muted)", marginBottom: 22, lineHeight: 1.6 }}>
              This clears your local session. Your data on the server is safe.
            </div>
            <div style={{ display: "flex", gap: 10, justifyContent: "center" }}>
              <button className="btn-ghost"   onClick={() => setConfirmClear(false)}>Cancel</button>
              <button className="btn-primary" onClick={clearAll}
                style={{ background: "#ef4444", boxShadow: "none" }}>Clear</button>
            </div>
          </div>
        </div>
      )}

      {/* ── header ── */}
      <header className="flowcare-header">
        <div className="flowcare-header-left">
          <span className="flowcare-logo">🌸</span>
          <div>
            <div className="flowcare-name">FlowCare</div>
            <div className="flowcare-tagline">cycle wellness</div>
          </div>
        </div>
        <div className="flowcare-header-right">
          {inPMS && <div className="pms-banner">PMS window</div>}
          <span className="flowcare-username">{user?.username}</span>
          <button className="btn-ghost" onClick={logoutUser}>Sign out</button>
        </div>
      </header>

      {/* ── nav ── */}
      <nav className="flowcare-nav">
        {[
          { id: "Home",     icon: "🏠" },
          { id: "Log",      icon: "📝" },
          { id: "Insights", icon: "📊" },
          { id: "Chat",     icon: "💬" },
        ].map(({ id, icon }) => (
          <button key={id} className={`flowcare-tab ${tab === id ? "active" : ""}`} onClick={() => setTab(id)}>
            <span>{icon}</span>{id}
          </button>
        ))}
      </nav>

      {/* ══ MAIN ══ */}
      <main className="flowcare-main">

        {/* ════ HOME ════ */}
        {tab === "Home" && (
          <div className="flowcare-grid">

            {/* Phase ring + countdowns */}
            <div className="flowcare-card span-full">
              <div style={{ display: "flex", flexWrap: "wrap", gap: 24, alignItems: "center", justifyContent: "space-between" }}>
                {phase
                  ? <PhaseRing phase={phase} cycleDay={cycleDay} totalDays={Math.round(avgCycle) || 28} />
                  : (
                    <div style={{ color: "var(--muted)", fontSize: 14 }}>
                      Log your first period start to see your cycle phase.
                    </div>
                  )
                }
                <div style={{ display: "flex", gap: 12, flexWrap: "wrap", flex: 1, justifyContent: "flex-end" }}>
                  <CountdownCard label="Next period"  date={nextPeriodDate} color="var(--pink)"   icon="🌸" />
                  <CountdownCard label="Ovulation"    date={ovulationDate}  color="var(--amber)"  icon="✨" />
                  <CountdownCard label="PMS window"   date={pmsStartDate}   color="var(--indigo)" icon="🌙" />
                </div>
              </div>
            </div>

            {/* Reminders */}
            {reminders.length > 0 && (
              <div className="flowcare-card span-full">
                <div className="flowcare-card-title" style={{ marginBottom: 14 }}>Upcoming reminders</div>
                {reminders.slice(0, 4).map(rem => (
                  <div key={rem.id} className="reminder-item">
                    <span className="reminder-icon">🔔</span>
                    <div style={{ flex: 1 }}>
                      <div>{rem.message || rem.reminder_type}</div>
                      {rem.days_until !== undefined && (
                        <div className="reminder-days">
                          {rem.days_until === 0 ? "Today" : rem.days_until > 0 ? `In ${rem.days_until} days` : `${Math.abs(rem.days_until)} days ago`}
                        </div>
                      )}
                    </div>
                    <button className="reminder-dismiss" onClick={() => dismissReminder(rem.id)} title="Dismiss">✕</button>
                  </div>
                ))}
              </div>
            )}

            {/* Cycle chart */}
            <div className="flowcare-card span-full">
              <div className="flowcare-card-header">
                <div>
                  <div className="flowcare-card-title">Cycle history</div>
                  {cycleLengths.length > 0 && (
                    <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 3 }}>
                      {cycleLengths.length} recorded cycle{cycleLengths.length !== 1 ? "s" : ""}
                    </div>
                  )}
                </div>
                <button className="btn-sm" onClick={fetchPrediction} disabled={predLoading}>
                  {predLoading ? "Updating…" : "Refresh prediction"}
                </button>
              </div>

              <CycleChart
                lengths={cycleLengths}
                predicted={prediction?.predicted_cycle_length || (avgCycle ? Math.round(avgCycle) : null)}
                lowerCI={prediction?.lower_confidence_bound}
                upperCI={prediction?.upper_confidence_bound}
                avg={avgCycle}
                ewma={ewmaSeries}
              />

              {/* Prediction stats row */}
              {(prediction || avgCycle) && (
                <div style={{ display: "flex", gap: 12, flexWrap: "wrap", marginTop: 18 }}>
                  {prediction?.predicted_cycle_length && (
                    <StatBox label="Predicted length"
                      value={`${Math.round(prediction.predicted_cycle_length)} days`}
                      color="var(--amber)" />
                  )}
                  {nextPeriodDate && (
                    <StatBox label="Next period" value={fmtShort(nextPeriodDate)} color="var(--pink)" />
                  )}
                  {prediction?.confidence && (
                    <StatBox label="Confidence" value={prediction.confidence.split("(")[0].trim()} color="var(--green)" />
                  )}
                  {prediction?.mae != null && (
                    <StatBox label="Accuracy" value={`±${prediction.mae}d`} color="var(--indigo)" />
                  )}
                  {!prediction && avgCycle && (
                    <StatBox label="Average cycle" value={`${avgCycle.toFixed(1)} days`} color="var(--pink)" />
                  )}
                </div>
              )}
            </div>

            {/* Log period */}
            <div className="flowcare-card">
              <div className="flowcare-card-title">Log a period</div>
              <div style={{ display: "flex", gap: 8, marginTop: 14, flexWrap: "wrap", alignItems: "flex-end" }}>
                <div style={{ flex: 1, minWidth: 130 }}>
                  <label className="flowcare-label">Start date</label>
                  <input type="date" value={newStart}
                    onChange={e => setNewStart(e.target.value)}
                    className="flowcare-input" />
                </div>
                <div>
                  <label className="flowcare-label">Flow</label>
                  <select value={flowIntensity} onChange={e => setFlowIntensity(e.target.value)}
                    className="flowcare-select">
                    <option value="light">Light</option>
                    <option value="medium">Medium</option>
                    <option value="heavy">Heavy</option>
                  </select>
                </div>
                <button className="btn-primary" onClick={addCycle}>Log</button>
              </div>
            </div>

            {/* Period history */}
            <div className="flowcare-card">
              <div className="flowcare-card-title">Period history</div>
              <div style={{ marginTop: 14 }}>
                {sortedCycles.length === 0
                  ? <p style={{ color: "var(--muted)", fontSize: 13 }}>No periods logged yet.</p>
                  : [...sortedCycles].reverse().slice(0, 6).map(c => (
                    <div key={c.id || c.start_date} className="hist-item">
                      <div>
                        <span style={{ fontWeight: 600 }}>{fmtFull(c.start_date)}</span>
                        <span className={`flow-badge flow-${c.flow_intensity || "medium"}`}>
                          {c.flow_intensity || "medium"}
                        </span>
                      </div>
                      <button className="btn-danger" onClick={() => removeCycle(c.start_date)}>✕</button>
                    </div>
                  ))
                }
              </div>
            </div>

          </div>
        )}

        {/* ════ LOG ════ */}
        {tab === "Log" && (
          <div className="flowcare-grid">
            <div className="flowcare-card span-full" style={{ maxWidth: 600, margin: "0 auto", width: "100%" }}>
              <div className="flowcare-card-title">Daily check-in</div>
              <p className="flowcare-card-sub">
                How are you doing today? We'll find patterns in your data over time.
              </p>

              {/* Date */}
              <div style={{ marginBottom: 20 }}>
                <label className="flowcare-label">Date</label>
                <input type="date" value={logDate}
                  onChange={e => setLogDate(e.target.value)}
                  className="flowcare-input" style={{ maxWidth: 200 }} />
              </div>

              {/* Mood */}
              <div style={{ marginBottom: 20 }}>
                <label className="flowcare-label">How are you feeling?</label>
                <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
                  {MOODS.map(m => (
                    <button key={m.val}
                      className={`mood-btn ${mood === m.val ? "on" : ""}`}
                      onClick={() => setMood(m.val)}>
                      <span style={{ fontSize: 24 }}>{m.icon}</span>
                      <span>{m.label}</span>
                    </button>
                  ))}
                </div>
              </div>

              {/* Energy */}
              <div style={{ marginBottom: 22 }}>
                <label className="flowcare-label">Energy level — {energy}/10</label>
                <input type="range" min={1} max={10} value={energy}
                  onChange={e => setEnergy(Number(e.target.value))} />
                <div style={{ display: "flex", justifyContent: "space-between", fontSize: 11, color: "var(--muted)", marginTop: 4 }}>
                  <span>Very low</span><span>High</span>
                </div>
              </div>

              {/* Symptoms */}
              <div style={{ marginBottom: 22 }}>
                <label className="flowcare-label">Symptoms today</label>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 8 }}>
                  {SYMPTOMS.map(s => (
                    <button key={s}
                      className={`flowcare-pill ${selSymptoms.includes(s) ? "on" : ""}`}
                      onClick={() => setSelSymptoms(p => p.includes(s) ? p.filter(x => x !== s) : [...p, s])}>
                      {s}
                    </button>
                  ))}
                </div>
              </div>

              {/* Notes */}
              <div style={{ marginBottom: 22 }}>
                <label className="flowcare-label">Notes</label>
                <textarea value={notes} onChange={e => setNotes(e.target.value)}
                  placeholder="Anything you want to remember…"
                  className="flowcare-textarea" />
              </div>

              <button className="btn-primary" onClick={saveLog} style={{ width: "100%" }}>
                Save check-in
              </button>

              {/* Emotional state result */}
              {emotionResult?.classification && (
                <div className="emotion-card">
                  <div style={{ fontSize: 11, fontWeight: 700, color: "var(--muted)", marginBottom: 12, textTransform: "uppercase", letterSpacing: "0.1em" }}>
                    Wellness snapshot
                  </div>
                  <div style={{ display: "flex", alignItems: "center", gap: 16 }}>
                    <div style={{ fontSize: 44 }}>
                      {emotionResult.classification.state === "positive"  && "😊"}
                      {emotionResult.classification.state === "anxious"   && "😰"}
                      {emotionResult.classification.state === "irritable" && "😤"}
                      {emotionResult.classification.state === "sad"       && "😢"}
                      {emotionResult.classification.state === "tired"     && "😴"}
                      {emotionResult.classification.state === "neutral"   && "😐"}
                      {emotionResult.classification.state === "energetic" && "⚡"}
                      {emotionResult.classification.state === "confident" && "💪"}
                      {emotionResult.classification.state === "focused"   && "🎯"}
                    </div>
                    <div>
                      <div style={{ fontSize: 20, fontWeight: 700, textTransform: "capitalize" }}>
                        {emotionResult.classification.state}
                      </div>
                      {emotionResult.classification.subtype && (
                        <div style={{ fontSize: 12, color: "var(--muted)", marginTop: 3 }}>
                          {emotionResult.classification.subtype}
                        </div>
                      )}
                    </div>
                  </div>

                  {emotionResult.classification.suggestion && (
                    <div className="emotion-suggestion">
                      💡 {emotionResult.classification.suggestion}
                    </div>
                  )}

                  {emotionResult.phase && (
                    <div className="emotion-phase">
                      {PHASE_INFO[emotionResult.phase]?.icon} {PHASE_INFO[emotionResult.phase]?.label} phase
                      {emotionResult.cycle_day ? ` · Day ${emotionResult.cycle_day}` : ""}
                    </div>
                  )}
                </div>
              )}

              <p style={{ fontSize: 11, color: "var(--muted)", marginTop: 16, lineHeight: 1.5, textAlign: "center" }}>
                Not a medical tool. For health concerns, please consult a professional.
              </p>
            </div>
          </div>
        )}

        {/* ════ INSIGHTS ════ */}
        {tab === "Insights" && (
          <div className="flowcare-grid">

            {/* Cycle summary */}
            <div className="flowcare-card">
              <div className="flowcare-card-title">Your cycle</div>
              <div style={{ display: "flex", gap: 10, flexWrap: "wrap", marginTop: 14 }}>
                <StatBox label="Average length"
                  value={avgCycle ? `${avgCycle.toFixed(1)} d` : "–"}
                  color="var(--pink)" />
                <StatBox label="Consistency"
                  value={
                    cycleStdDev === null ? "–"
                    : cycleStdDev <= 2 ? "Regular"
                    : cycleStdDev <= 5 ? "Moderate"
                    : "Variable"
                  }
                  color={
                    cycleStdDev === null ? "#888"
                    : cycleStdDev <= 2 ? "var(--green)"
                    : cycleStdDev <= 5 ? "var(--amber)"
                    : "var(--red)"
                  } />
                <StatBox label="Cycles logged" value={String(sortedCycles.length)} color="var(--indigo)" />
              </div>

              {cycleStdDev !== null && (
                <div style={{
                  marginTop: 16, padding: "11px 14px",
                  background: "#fdf8fb", borderRadius: 12,
                  fontSize: 13, lineHeight: 1.6, color: "#6b3d52"
                }}>
                  {cycleStdDev <= 2
                    ? "🟢 Your cycle is very consistent — predictions will be accurate."
                    : cycleStdDev <= 5
                    ? "🟡 Some variation in your cycle. Keeping tracking improves accuracy."
                    : "🔴 Your cycle shows noticeable variation. Stress, diet, and sleep can all affect this."}
                </div>
              )}
            </div>

            {/* Symptom frequency */}
            <div className="flowcare-card">
              <div className="flowcare-card-title">Symptom patterns</div>
              <p className="flowcare-card-sub">Based on your last 30 check-ins.</p>
              {SYMPTOMS.map(s => (
                <div key={s} className="sym-row">
                  <div className="sym-top">
                    <span>{s}</span>
                    <span style={{ color: "var(--muted)" }}>{symptomFreq[s]}×</span>
                  </div>
                  <div className="sym-track">
                    <div className="sym-fill" style={{
                      width: `${(symptomFreq[s] / maxFreq) * 100}%`,
                      background: symptomFreq[s] >= 6 ? "var(--red)" : symptomFreq[s] >= 3 ? "var(--amber)" : "var(--green)",
                    }} />
                  </div>
                </div>
              ))}
            </div>

            {/* Personalized tips */}
            <div className="flowcare-card span-full">
              <div className="flowcare-card-title">Personalized guidance</div>
              <p className="flowcare-card-sub">Tailored to your patterns from the last 30 days.</p>
              <div style={{ display: "grid", gap: 12, gridTemplateColumns: "repeat(auto-fill, minmax(240px, 1fr))" }}>
                {tips.map((tip, i) => (
                  <div key={i} className="tip-card" style={{ animationDelay: `${i * 0.07}s` }}>
                    <div className="tip-icon">{tip.icon}</div>
                    <div className="tip-title">{tip.title}</div>
                    <div className="tip-body">{tip.body}</div>
                  </div>
                ))}
              </div>
            </div>

          </div>
        )}

        {/* ════ CHAT ════ */}
        {tab === "Chat" && (
          <div style={{ maxWidth: 680, margin: "0 auto", width: "100%" }}>
            <div className="flowcare-card">
              <div className="flowcare-card-title">Ask me anything</div>
              <p className="flowcare-card-sub">
                Questions about your cycle, symptoms, or how you're feeling — I'm here to help.
              </p>

              <div className="chat-shell">
                <div className="chat-messages" ref={chatRef}>
                  {chatHistory.length === 0 && (
                    <div style={{ textAlign: "center", padding: "32px 0" }}>
                      <div style={{ fontSize: 44, marginBottom: 14 }}>💬</div>
                      <p style={{ color: "var(--muted)", fontSize: 14, marginBottom: 14 }}>
                        Try asking:
                      </p>
                      <div style={{ display: "flex", flexWrap: "wrap", gap: 8, justifyContent: "center" }}>
                        {QUICK_REPLIES.map(q => (
                          <button key={q} className="quick-chip" onClick={() => setChatInput(q)}>{q}</button>
                        ))}
                      </div>
                    </div>
                  )}
                  {chatHistory.map((m, i) => (
                    <div key={i} className={`chat-msg ${m.role === "user" ? "chat-user" : "chat-bot"}`}>
                      {m.text}
                    </div>
                  ))}
                  {chatLoading && (
                    <div className="chat-msg chat-bot">
                      <span className="typing-dots">
                        <span>.</span><span>.</span><span>.</span>
                      </span>
                    </div>
                  )}
                </div>

                <div className="chat-input-row">
                  <input
                    value={chatInput}
                    onChange={e => setChatInput(e.target.value)}
                    onKeyDown={e => e.key === "Enter" && sendChat()}
                    placeholder="Type a question…"
                    className="flowcare-input"
                    style={{ flex: 1, marginBottom: 0 }}
                  />
                  <button className="btn-primary" onClick={sendChat} disabled={chatLoading}>Send</button>
                </div>

                {chatHistory.length > 0 && (
                  <div style={{ display: "flex", flexWrap: "wrap", gap: 6, marginTop: 10 }}>
                    {QUICK_REPLIES.slice(0, 3).map(q => (
                      <button key={q} className="quick-chip" onClick={() => setChatInput(q)}>{q}</button>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>
        )}

      </main>

      {/* ── footer ── */}
      <footer className="flowcare-footer">
        <button className="btn-ghost" style={{ fontSize: 11, padding: "6px 12px" }}
          onClick={() => setConfirmClear(true)}>
          Clear local data
        </button>
        <span>FlowCare · cycle wellness</span>      </footer>
    </div>
  );
}