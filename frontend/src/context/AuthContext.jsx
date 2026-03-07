import { createContext, useContext, useEffect, useState } from "react";
import { getMe, login as apiLogin, register as apiRegister, logout as apiLogout } from "../api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser]       = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    getMe()
      .then(setUser)
      .catch(() => setUser(null))
      .finally(() => setLoading(false));
  }, []);

  async function loginUser(username, password) {
    await apiLogin(username, password);
    const profile = await getMe();
    setUser(profile);
    return profile;
  }

  async function registerUser(username, email, password, extra = {}) {
    await apiRegister(username, email, password, extra);
    const profile = await getMe();
    setUser(profile);
    return profile;
  }

  async function logoutUser() {
    await apiLogout();
    setUser(null);
    try {
      await apiLogout();
    } finally { 
      setUser(null); 
    }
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