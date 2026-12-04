import { useRouter } from "expo-router";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import type { Me } from "@chefbro/shared-types";

import { api, clearStoredSession, exchangeRefreshToken, setSessionTokens } from "./api";

interface AuthState {
  me: Me | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<Me>;
  register: (email: string, password: string, displayName: string) => Promise<Me>;
  refreshMe: () => Promise<Me | null>;
  logout: () => Promise<void>;
}

const AuthContext = createContext<AuthState | null>(null);

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <AuthProvider>");
  return context;
}

export function AuthProvider({ children }: { children: ReactNode }) {
  const [me, setMe] = useState<Me | null>(null);
  const [loading, setLoading] = useState(true);
  const router = useRouter();

  const refreshMe = useCallback(async () => {
    try {
      const account = await api.me();
      setMe(account);
      return account;
    } catch {
      setMe(null);
      return null;
    }
  }, []);

  useEffect(() => {
    (async () => {
      const tokens = await exchangeRefreshToken();
      if (tokens) await refreshMe();
      setLoading(false);
    })();
  }, [refreshMe]);

  const login = useCallback(
    async (email: string, password: string) => {
      const result = await api.login({ email, password });
      setSessionTokens(result.tokens);
      const account = await refreshMe();
      return account as Me;
    },
    [refreshMe],
  );

  const register = useCallback(
    async (email: string, password: string, displayName: string) => {
      const result = await api.register({ email, password, display_name: displayName });
      setSessionTokens(result.tokens);
      const account = await refreshMe();
      return account as Me;
    },
    [refreshMe],
  );

  const logout = useCallback(async () => {
    try {
      await api.logout(true);
    } catch {
      // Local sign-out must succeed even when the network call does not.
    }
    await clearStoredSession();
    setMe(null);
    router.replace("/login");
  }, [router]);

  const value = useMemo(
    () => ({ me, loading, login, register, refreshMe, logout }),
    [me, loading, login, register, refreshMe, logout],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}
