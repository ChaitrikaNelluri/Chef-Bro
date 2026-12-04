import * as SecureStore from "expo-secure-store";

import { createApiClient } from "@chefbro/api-client";
import type { Tokens } from "@chefbro/shared-types";

/**
 * Mobile auth: the access token stays in memory, the refresh token lives in the OS keychain
 * (SecureStore) — never AsyncStorage. On launch the app exchanges the stored refresh token for a
 * new access token, so a stolen device backup does not contain a readable session.
 */
export const API_BASE_URL = process.env.EXPO_PUBLIC_API_URL ?? "http://localhost:8000/api/v1";

const REFRESH_KEY = "chefbro.refresh_token";
let accessToken: string | null = null;

export function currentAccessToken() {
  return accessToken;
}

async function persistRefreshToken(token: string) {
  try {
    await SecureStore.setItemAsync(REFRESH_KEY, token);
  } catch {
    // Keychain unavailable (e.g. web target): the session simply won't survive a reload.
  }
}

export async function exchangeRefreshToken(): Promise<Tokens | null> {
  let stored: string | null = null;
  try {
    stored = await SecureStore.getItemAsync(REFRESH_KEY);
  } catch {
    stored = null;
  }
  if (!stored) return null;
  try {
    const response = await fetch(`${API_BASE_URL}/auth/refresh`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ refresh_token: stored }),
    });
    if (!response.ok) {
      await clearStoredSession();
      return null;
    }
    const tokens = (await response.json()) as Tokens;
    accessToken = tokens.access_token;
    await persistRefreshToken(tokens.refresh_token);
    return tokens;
  } catch {
    return null;
  }
}

export async function clearStoredSession() {
  accessToken = null;
  try {
    await SecureStore.deleteItemAsync(REFRESH_KEY);
  } catch {
    // ignore: nothing stored
  }
}

export const api = createApiClient({
  baseUrl: API_BASE_URL,
  getToken: () => accessToken,
  onTokens: (tokens) => {
    accessToken = tokens.access_token;
    void persistRefreshToken(tokens.refresh_token);
  },
  refresh: exchangeRefreshToken,
  credentials: "omit",
});

export function setSessionTokens(tokens: Tokens) {
  accessToken = tokens.access_token;
  void persistRefreshToken(tokens.refresh_token);
}
