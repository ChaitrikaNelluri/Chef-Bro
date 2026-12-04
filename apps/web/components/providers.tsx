"use client";

import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { useRouter } from "next/navigation";
import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
  type ReactNode,
} from "react";

import { api, setAccessToken, setSessionExpiredHandler } from "@/lib/api";
import type { Me, Tokens } from "@chefbro/shared-types";

interface AuthState {
  me: Me | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<Me>;
  register: (email: string, password: string, displayName: string) => Promise<Me>;
  logout: () => Promise<void>;
  refreshMe: () => Promise<Me | null>;
}

const AuthContext = createContext<AuthState | null>(null);

export function useAuth(): AuthState {
  const context = useContext(AuthContext);
  if (!context) throw new Error("useAuth must be used inside <Providers>");
  return context;
}

function AuthProvider({ children }: { children: ReactNode }) {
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
    let cancelled = false;
    (async () => {
      // Re-establish a session from the HttpOnly refresh cookie, then load the account.
      try {
        const tokens = await api.refresh();
        setAccessToken(tokens.access_token);
      } catch {
        setAccessToken(null);
      }
      if (!cancelled) await refreshMe();
      if (!cancelled) setLoading(false);
    })();
    return () => {
      cancelled = true;
    };
  }, [refreshMe]);

  useEffect(() => {
    setSessionExpiredHandler(() => {
      setMe(null);
      router.push("/login?expired=1");
    });
    return () => setSessionExpiredHandler(null);
  }, [router]);

  const applyTokens = useCallback((tokens: Tokens) => {
    setAccessToken(tokens.access_token);
  }, []);

  const login = useCallback(
    async (email: string, password: string) => {
      const result = await api.login({ email, password });
      applyTokens(result.tokens);
      return (await refreshMe()) as Me;
    },
    [applyTokens, refreshMe],
  );

  const register = useCallback(
    async (email: string, password: string, displayName: string) => {
      const result = await api.register({ email, password, display_name: displayName });
      applyTokens(result.tokens);
      return (await refreshMe()) as Me;
    },
    [applyTokens, refreshMe],
  );

  const logout = useCallback(async () => {
    try {
      await api.logout(true);
    } catch {
      // Logging out must always clear local state, even if the network call fails.
    }
    setAccessToken(null);
    setMe(null);
    router.push("/login");
  }, [router]);

  const value = useMemo(
    () => ({ me, loading, login, register, logout, refreshMe }),
    [me, loading, login, register, logout, refreshMe],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function Providers({ children }: { children: ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            retry: 1,
            staleTime: 30_000,
            refetchOnWindowFocus: false,
          },
        },
      }),
  );

  return (
    <QueryClientProvider client={queryClient}>
      <AuthProvider>{children}</AuthProvider>
    </QueryClientProvider>
  );
}
