import { createContext, useCallback, useContext, useEffect, useMemo, useState, type ReactNode } from "react";

import {
  apiRequest,
  setApiAccessToken,
  setUnauthorizedHandler,
} from "@/shared/api/http-client";
import type { Session, TokenResponse } from "@/shared/types/api";

const tokenKey = "yani.session-token";

interface RegisterInput {
  email: string;
  display_name: string;
  password: string;
}

interface AuthContextValue {
  session: Session | null;
  restoring: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (input: RegisterInput) => Promise<void>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthContextValue | null>(null);

function storedToken(): string | null {
  try {
    return sessionStorage.getItem(tokenKey);
  } catch {
    return null;
  }
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [session, setSession] = useState<Session | null>(null);
  const [restoring, setRestoring] = useState(() => storedToken() !== null);

  const clearSession = useCallback(() => {
    sessionStorage.removeItem(tokenKey);
    setApiAccessToken(null);
    setSession(null);
  }, []);

  const establishSession = useCallback(async (token: string) => {
    sessionStorage.setItem(tokenKey, token);
    setApiAccessToken(token);
    try {
      const current = await apiRequest<Session>("/auth/session", { method: "GET" });
      setSession(current);
    } catch (error) {
      clearSession();
      throw error;
    }
  }, [clearSession]);

  useEffect(() => {
    setUnauthorizedHandler(clearSession);
    const token = storedToken();
    if (!token) {
      setApiAccessToken(null);
      return () => setUnauthorizedHandler(null);
    }
    setApiAccessToken(token);
    void apiRequest<Session>("/auth/session", { method: "GET" })
      .then(setSession)
      .catch(clearSession)
      .finally(() => setRestoring(false));
    return () => setUnauthorizedHandler(null);
  }, [clearSession]);

  const login = useCallback(
    async (email: string, password: string) => {
      const body = new URLSearchParams({ username: email, password });
      const token = await apiRequest<TokenResponse>("/auth/token", { method: "POST", body });
      await establishSession(token.access_token);
    },
    [establishSession],
  );

  const register = useCallback(
    async (input: RegisterInput) => {
      const token = await apiRequest<TokenResponse>("/auth/register", {
        method: "POST",
        body: input,
      });
      await establishSession(token.access_token);
    },
    [establishSession],
  );

  const logout = useCallback(async () => {
    try {
      await apiRequest<void>("/auth/session", { method: "DELETE" });
    } finally {
      clearSession();
    }
  }, [clearSession]);

  const value = useMemo(
    () => ({ session, restoring, login, register, logout }),
    [session, restoring, login, register, logout],
  );
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth(): AuthContextValue {
  const value = useContext(AuthContext);
  if (!value) throw new Error("useAuth must be used within AuthProvider");
  return value;
}
