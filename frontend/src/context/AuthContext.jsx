import React, { createContext, useCallback, useContext, useEffect, useState } from "react";
import api, {
  getStoredTokens,
  getStoredUser,
  setStoredTokens,
  setStoredUser,
} from "../services/api";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(() => getStoredUser());
  const [loading, setLoading] = useState(() => Boolean(getStoredTokens()?.access));

  const refreshProfile = useCallback(async () => {
    const tokens = getStoredTokens();
    if (!tokens?.access) {
      setLoading(false);
      return null;
    }
    try {
      const res = await api.get("/auth/profile/");
      setUser(res.data);
      setStoredUser(res.data);
      return res.data;
    } catch {
      setUser(null);
      setStoredUser(null);
      setStoredTokens(null);
      return null;
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    refreshProfile();
    const onExpired = () => {
      setUser(null);
      setStoredUser(null);
      setStoredTokens(null);
    };
    window.addEventListener("bta-auth-expired", onExpired);
    return () => window.removeEventListener("bta-auth-expired", onExpired);
  }, [refreshProfile]);

  const login = async (email, password) => {
    const res = await api.post("/auth/login/", { email, password });
    setStoredTokens({ access: res.data.access, refresh: res.data.refresh });
    setStoredUser(res.data.user);
    setUser(res.data.user);
    return res.data.user;
  };

  const register = async (payload) => {
    const res = await api.post("/auth/register/", payload);
    setStoredTokens({ access: res.data.access, refresh: res.data.refresh });
    setStoredUser(res.data.user);
    setUser(res.data.user);
    return res.data.user;
  };

  const logout = async () => {
    const tokens = getStoredTokens();
    try {
      if (tokens?.refresh) {
        await api.post("/auth/logout/", { refresh: tokens.refresh });
      }
    } catch {
      // Clear local session regardless of server response
    } finally {
      setStoredTokens(null);
      setStoredUser(null);
      setUser(null);
    }
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, register, logout, refreshProfile, setUser }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
