"use client";

import { createApiClient } from "@chefbro/api-client";
import type { Tokens } from "@chefbro/shared-types";

const BASE_URL = process.env.NEXT_PUBLIC_API_URL ?? "/api/v1";

/**
 * The access token lives in memory only. On reload the app re-establishes a session by calling
 * /auth/refresh, which uses the HttpOnly refresh cookie the API sets. No token is written to
 * localStorage — an XSS cannot steal a refresh token from storage.
 */
let accessToken: string | null = null;
let onSessionExpired: (() => void) | null = null;

export const api = createApiClient({
  baseUrl: BASE_URL,
  getToken: () => accessToken,
  onTokens: (tokens: Tokens) => {
    accessToken = tokens.access_token;
  },
  refresh: async () => {
    try {
      const response = await fetch(`${BASE_URL}/auth/refresh`, {
        method: "POST",
        credentials: "include",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      });
      if (!response.ok) {
        accessToken = null;
        onSessionExpired?.();
        return null;
      }
      const tokens = (await response.json()) as Tokens;
      accessToken = tokens.access_token;
      return tokens;
    } catch {
      accessToken = null;
      return null;
    }
  },
  credentials: "include",
});

export function setAccessToken(token: string | null) {
  accessToken = token;
}

export function hasAccessToken() {
  return accessToken !== null;
}

export function setSessionExpiredHandler(handler: (() => void) | null) {
  onSessionExpired = handler;
}

export function apiBaseUrl() {
  return BASE_URL;
}
