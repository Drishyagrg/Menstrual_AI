import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { useAuth } from "../context/AuthContext";
import { forgotPassword } from "../api";
import "./Auth.css";

export default function LoginPage() {
  const { loginUser }   = useAuth();
  const navigate        = useNavigate();
  const [email, setEmail]       = useState("");
  const [password, setPassword] = useState("");
  const [error, setError]       = useState("");
  const [loading, setLoading]   = useState(false);
  const [showForgot, setShowForgot] = useState(false);
  const [forgotLoading, setForgotLoading] = useState(false);
  const [forgotMsg, setForgotMsg] = useState("");

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");
    if (!email.trim() || !password) {
      setError("Please enter your email and password.");
      return;
    }
    setLoading(true);
    try {
      await loginUser(email.trim(), password);
      navigate("/");
    } catch (err) {
      setError(err.message || "Login failed. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  async function handleForgotPassword() {
    setError("");
    setForgotMsg("");
    if (!email.trim()) {
      setError("Please enter your email first.");
      return;
    }
    setForgotLoading(true);
    try {
      await forgotPassword(email.trim());
      setForgotMsg("If that email exists, a reset link has been sent.");
      setShowForgot(false);
    } catch (err) {
      setError(err.message || "Could not send reset link.");
    } finally {
      setForgotLoading(false);
    }
  }

  return (
    <div className="auth-page">
      <div className="auth-card">
        <div className="auth-logo">
          <span className="auth-logo-icon">🌸</span>
          <h1 className="auth-title">FlowCare</h1>
          <p className="auth-subtitle">cycle wellness</p>
        </div>

        <form className="auth-form" onSubmit={handleSubmit}>
          <h2 className="auth-heading">Welcome back</h2>

          {error && <div className="auth-error">{error}</div>}
          {forgotMsg && <div className="auth-success">{forgotMsg}</div>}

          <label className="auth-label">
            <span>Email</span>
            <input
              type="email"
              className="auth-input"
              placeholder="Enter your email"
              value={email}
              onChange={e => setEmail(e.target.value)}
              autoFocus
              autoComplete="email"
            />
          </label>

          <label className="auth-label">
            <span>Password</span>
            <input
              type="password"
              className="auth-input"
              placeholder="Enter your password"
              value={password}
              onChange={e => setPassword(e.target.value)}
              autoComplete="current-password"
            />
          </label>

          <button type="submit" className="auth-btn" disabled={loading}>
            {loading ? "Signing in…" : "Sign In"}
          </button>
        </form>

        <p className="auth-switch" style={{ marginTop: 8 }}>
          {!showForgot ? (
            <span>
              Forgot your password?{" "}
              <button type="button" className="auth-link-btn" onClick={() => setShowForgot(true)}>
                Send reset link
              </button>
            </span>
          ) : (
            <span>
              <button
                type="button"
                className="auth-link-btn"
                disabled={forgotLoading}
                onClick={handleForgotPassword}
              >
                {forgotLoading ? "Sending..." : "Send reset link to this email"}
              </button>
              {" · "}
              <button type="button" className="auth-link-btn" onClick={() => setShowForgot(false)}>
                Cancel
              </button>
            </span>
          )}
        </p>

        <p className="auth-switch">
          Don't have an account? <Link to="/register">Create one</Link>
        </p>
      </div>
    </div>
  );
}