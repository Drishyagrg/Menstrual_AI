import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import "./Auth.css";

export default function RegisterPage() {
  const { registerUser } = useAuth();
  const navigate         = useNavigate();
  const [username,    setUsername]    = useState("");
  const [email,       setEmail]       = useState("");
  const [password,    setPassword]    = useState("");
  const [confirm,     setConfirm]     = useState("");
  const [dateOfBirth, setDateOfBirth] = useState("");
  const [error,       setError]       = useState("");
  const [loading,     setLoading]     = useState(false);

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    if (!username.trim() || !password) {
      setError("Username and password are required.");
      return;
    }
    if (password.length < 6) {
      setError("Password must be at least 6 characters.");
      return;
    }
    if (password !== confirm) {
      setError("Passwords do not match.");
      return;
    }
    setLoading(true);
    try {
      const extra = {};
      if (dateOfBirth) extra.date_of_birth = dateOfBirth;
      await registerUser(username.trim(), email.trim(), password, extra);
      navigate("/");
    } catch (err) {
      setError(err.message || "Registration failed. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-logo">
          <span className="auth-logo-icon">🌸</span>
          <h1 className="auth-title">FlowCare</h1>
          <p className="auth-subtitle">start your journey</p>
        </div>

        <form className="auth-form" onSubmit={handleSubmit}>
          <h2 className="auth-heading">Create Account</h2>

          {error && <div className="auth-error">{error}</div>}

          <label className="auth-label">
            <span>Username *</span>
            <input
              type="text"
              className="auth-input"
              placeholder="Choose a username"
              value={username}
              onChange={e => setUsername(e.target.value)}
              autoFocus
              autoComplete="username"
            />
          </label>

          <label className="auth-label">
            <span>Email</span>
            <input
              type="email"
              className="auth-input"
              placeholder="you@example.com"
              value={email}
              onChange={e => setEmail(e.target.value)}
              autoComplete="email"
            />
          </label>

          <label className="auth-label">
            <span>Password *</span>
            <input
              type="password"
              className="auth-input"
              placeholder="At least 6 characters"
              value={password}
              onChange={e => setPassword(e.target.value)}
              autoComplete="new-password"
            />
          </label>

          <label className="auth-label">
            <span>Confirm Password *</span>
            <input
              type="password"
              className="auth-input"
              placeholder="Re-enter your password"
              value={confirm}
              onChange={e => setConfirm(e.target.value)}
              autoComplete="new-password"
            />
          </label>

          <label className="auth-label">
            <span>Date of Birth</span>
            <input
              type="date"
              className="auth-input"
              value={dateOfBirth}
              onChange={e => setDateOfBirth(e.target.value)}
            />
          </label>

          <button type="submit" className="auth-btn" disabled={loading}>
            {loading ? "Creating account…" : "Create Account"}
          </button>
        </form>

        <p className="auth-switch">
          Already have an account? <Link to="/login">Sign in</Link>
        </p>
      </div>
    </div>
  );
}