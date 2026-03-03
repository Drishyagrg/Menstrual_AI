import { createContext, useContext, useEffect, useState } from "react";
import { getMe, login as apiLogin, register as apiRegister, logout as apiLogout } from "../api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);       // { user_id, username, email, ... }
  const [loading, setLoading] = useState(true);  // initial session check

  // On mount, check if the user already has a session
  useEffect(() => {
    getMe()
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  async function loginUser(username, password) {
    const data = await apiLogin(username, password);
    // After login, fetch full profile
    const profile = await getMe();
    setUser(profile);
    return data;
  }

  async function registerUser(username, email, password, extra = {}) {
    const data = await apiRegister(username, email, password, extra);
    const profile = await getMe();
    setUser(profile);
    return data;
  }

  async function logoutUser() {
    await apiLogout();
    setUser(null);
  }

  return (
    <AuthContext.Provider value={{ user, loading, loginUser, registerUser, logoutUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used within AuthProvider");
  return ctx;
}
