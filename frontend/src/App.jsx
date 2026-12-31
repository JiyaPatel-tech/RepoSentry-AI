import { useEffect, useState } from "react";
import { apiRequest, login, register, logout } from "./api";
import "./App.css";
import Dashboard from "./Dashboard";

const EMPTY_WORKSPACE = {
  user: {
    full_name: "",
    email: "",
    role: "analyst",
  },
  repositories: [],
  investigations: [],
  findings: [],
};

function ShieldIcon({ className = "lp-brand-shield" }) {
  return (
    <svg
      className={className}
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="1.9"
      strokeLinecap="round"
      strokeLinejoin="round"
    >
      <path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z" />
      <path d="M9 12l2 2 4-4" />
    </svg>
  );
}

function App() {
  const [showAuthModal, setShowAuthModal] = useState(false);
  const [mode, setMode] = useState("login"); // "login" | "register"
  const [form, setForm] = useState({
    fullName: "",
    email: "",
    password: "",
  });
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!localStorage.getItem("reposentry_token")) return;

    apiRequest("/auth/me")
      .then((profile) => {
        setUser(profile);
        setShowAuthModal(false);
      })
      .catch(() => logout());
  }, []);

  function handleChange(event) {
    setForm({
      ...form,
      [event.target.name]: event.target.value,
    });
  }

  async function handleSubmit(event) {
    event.preventDefault();
    setError("");
    setLoading(true);

    try {
      if (mode === "register") {
        await register(form.fullName, form.email, form.password);
      }

      await login(form.email, form.password);
      const profile = await apiRequest("/auth/me");
      setUser(profile);
      setShowAuthModal(false);
    } catch (err) {
      setError(err.message);
    } finally {
      setLoading(false);
    }
  }

  function handleLogout() {
    logout();
    setUser(null);
    setShowAuthModal(false);
    setForm({ fullName: "", email: "", password: "" });
  }

  // Logged-in real workspace
  if (user) {
    return <Dashboard user={user} onLogout={handleLogout} />;
  }

  // Logged-out view: real Dashboard background (empty, "no repo selected")
  // Clicking anywhere opens the login modal with the dashboard blurred behind it
  return (
    <div className="rs-guest-shell">
      <div
        className={`rs-dashboard-bg ${showAuthModal ? "is-blurred" : ""}`}
        aria-hidden={showAuthModal}
      >
        <Dashboard
          user={EMPTY_WORKSPACE.user}
          isDemo
          demoData={EMPTY_WORKSPACE}
          onLogout={() => setShowAuthModal(true)}
        />
      </div>

      {!showAuthModal && (
        <div
          className="rs-click-capture"
          onClick={() => setShowAuthModal(true)}
          role="button"
          tabIndex={0}
          aria-label="Click anywhere to sign in"
          onKeyDown={(e) => {
            if (e.key === "Enter" || e.key === " ") setShowAuthModal(true);
          }}
        />
      )}

      {showAuthModal && (
        <div
          className="lp-auth-overlay"
          onClick={() => setShowAuthModal(false)}
        >
          <section
            className="lp-auth-card"
            onClick={(e) => e.stopPropagation()}
          >
            <button
              type="button"
              className="lp-auth-close"
              onClick={() => setShowAuthModal(false)}
              aria-label="Close sign in dialog"
            >
              ×
            </button>

            <div className="lp-auth-badge">
              <ShieldIcon className="lp-auth-badge-icon" />
            </div>
            <p className="lp-eyebrow">EVIDENCE-GROUNDED CODE INTELLIGENCE</p>
            <h1 className="lp-auth-title">
              {mode === "login" ? "Welcome back" : "Create your workspace"}
            </h1>
            <p className="lp-auth-subtitle">
              {mode === "login"
                ? "Sign in to select a repository and run evidence-backed investigations."
                : "Create an account to ingest repositories and verify citations."}
            </p>

            <div className="lp-auth-tabs" role="tablist">
              <button
                type="button"
                role="tab"
                aria-selected={mode === "login"}
                className={mode === "login" ? "active" : ""}
                onClick={() => {
                  setMode("login");
                  setError("");
                }}
              >
                Sign in
              </button>
              <button
                type="button"
                role="tab"
                aria-selected={mode === "register"}
                className={mode === "register" ? "active" : ""}
                onClick={() => {
                  setMode("register");
                  setError("");
                }}
              >
                Create account
              </button>
            </div>

            <form className="lp-auth-form" onSubmit={handleSubmit}>
              {mode === "register" && (
                <label className="lp-field">
                  <span>Full name</span>
                  <input
                    name="fullName"
                    type="text"
                    placeholder="Jiya Patel"
                    value={form.fullName}
                    onChange={handleChange}
                    minLength={2}
                    maxLength={100}
                    required
                  />
                </label>
              )}

              <label className="lp-field">
                <span>Work email</span>
                <input
                  name="email"
                  type="email"
                  placeholder="you@company.com"
                  value={form.email}
                  onChange={handleChange}
                  required
                />
              </label>

              <label className="lp-field">
                <span>Password</span>
                <input
                  name="password"
                  type="password"
                  placeholder={
                    mode === "register"
                      ? "At least 8 characters"
                      : "Enter your password"
                  }
                  value={form.password}
                  onChange={handleChange}
                  minLength={mode === "register" ? 8 : 1}
                  required
                />
              </label>

              {error && <p className="lp-error-message">{error}</p>}

              <button
                className="lp-btn lp-btn-primary lp-btn-full"
                type="submit"
                disabled={loading}
              >
                {loading
                  ? "Please wait..."
                  : mode === "login"
                    ? "Sign in to workspace"
                    : "Create account"}
              </button>
            </form>
          </section>
        </div>
      )}
    </div>
  );
}

export default App;