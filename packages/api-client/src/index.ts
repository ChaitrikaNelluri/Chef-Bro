/**
 * Typed API client shared by the web and mobile apps.
 *
 * Auth model: the caller owns the access token (kept in memory on web, SecureStore on mobile) and
 * supplies an optional `refresh` callback. On a 401 the client calls it once, retries the request,
 * and gives up if the refresh returns null. Refresh cookies are handled by the platform layer
 * (`credentials: "include"` on web), so this package never stores a token itself.
 */
import type {
  AppNotification,
  ChatResponse,
  ConversationDetail,
  ConversationSummary,
  CookingSession,
  DailyNutrition,
  DashboardData,
  GroceryList,
  GroceryListSummary,
  IngredientSearchResponse,
  MealPlan,
  Me,
  NotificationPreference,
  NutritionResult,
  PantryAlerts,
  PantryItem,
  RecipeDetail,
  RecipeListResponse,
  RecipeSummary,
  RecommendationResponse,
  Tokens,
  VisionAnalysis,
  WeeklyNutrition,
} from "@chefbro/shared-types";

export class ApiError extends Error {
  status: number;
  code: string;
  details?: Record<string, unknown>;

  constructor(status: number, code: string, message: string, details?: Record<string, unknown>) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.code = code;
    this.details = details;
  }
}

export interface ApiClientOptions {
  baseUrl: string;
  getToken?: () => string | null;
  onTokens?: (tokens: Tokens) => void;
  refresh?: () => Promise<Tokens | null>;
  fetchImpl?: typeof fetch;
  credentials?: RequestCredentials;
}

export interface SseEvent {
  event: string;
  data: Record<string, unknown>;
}

function trimSlash(url: string) {
  return url.replace(/\/$/, "");
}

export function createApiClient(options: ApiClientOptions) {
  const base = trimSlash(options.baseUrl);
  const doFetch = options.fetchImpl ?? fetch;
  let refreshing: Promise<Tokens | null> | null = null;

  async function parse<T>(response: Response): Promise<T> {
    if (response.status === 204) return undefined as T;
    const text = await response.text();
    const body = text ? JSON.parse(text) : {};
    if (!response.ok) {
      const error = body?.error ?? {};
      throw new ApiError(
        response.status,
        error.code ?? "request_failed",
        error.message ?? "The request could not be completed.",
        error.details,
      );
    }
    return body as T;
  }

  async function raw(path: string, init: RequestInit = {}, isRetry = false): Promise<Response> {
    const token = options.getToken?.() ?? null;
    const headers = new Headers(init.headers);
    if (!headers.has("Content-Type") && init.body && !(init.body instanceof FormData)) {
      headers.set("Content-Type", "application/json");
    }
    if (token) headers.set("Authorization", `Bearer ${token}`);

    const response = await doFetch(`${base}${path}`, {
      ...init,
      headers,
      credentials: options.credentials ?? "include",
    });

    // A 401 on a normal call means the access token is missing or stale: try one refresh (the
    // platform supplies it, e.g. from the HttpOnly cookie). Auth endpoints are excluded so a bad
    // password is reported instead of triggering a pointless refresh.
    if (response.status === 401 && !isRetry && options.refresh && !path.startsWith("/auth/")) {
      refreshing = refreshing ?? options.refresh();
      let tokens: Tokens | null = null;
      try {
        tokens = await refreshing;
      } finally {
        refreshing = null;
      }
      if (tokens) {
        options.onTokens?.(tokens);
        return raw(path, init, true);
      }
    }
    return response;
  }

  async function request<T>(path: string, init: RequestInit = {}): Promise<T> {
    return parse<T>(await raw(path, init));
  }

  const json = (body: unknown): RequestInit => ({ method: "POST", body: JSON.stringify(body) });

  return {
    /* auth */
    register: (input: { email: string; password: string; display_name?: string }) =>
      request<{ user: { id: string; email: string }; tokens: Tokens }>(
        "/auth/register",
        json(input),
      ),
    login: (input: { email: string; password: string }) =>
      request<{ user: { id: string; email: string }; tokens: Tokens }>("/auth/login", json(input)),
    refresh: () => request<Tokens>("/auth/refresh", json({})),
    logout: (allDevices = false) =>
      request<void>("/auth/logout", {
        method: "POST",
        body: JSON.stringify({ all_devices: allDevices }),
      }),
    resetPassword: (token: string, new_password: string) =>
      request<void>("/auth/reset-password", json({ token, new_password })),
    forgotPassword: (email: string) =>
      request<{ detail: string; delivery_configured: boolean }>(
        "/auth/forgot-password",
        json({ email }),
      ),

    /* account */
    me: () => request<Me>("/users/me"),
    updateMe: (payload: unknown) =>
      request<Me>("/users/me", { method: "PUT", body: JSON.stringify(payload) }),
    updatePreferences: (payload: unknown) =>
      request<Me["preferences"]>("/users/preferences", {
        method: "PUT",
        body: JSON.stringify(payload),
      }),
    updateProfile: (payload: unknown) =>
      request<Me["profile"]>("/users/me/profile", {
        method: "PUT",
        body: JSON.stringify(payload),
      }),
    addAllergy: (ingredient_name: string) =>
      request<Me["allergies"][number]>(
        "/users/me/allergies",
        json({ ingredient_name, severity: "strict" }),
      ),
    removeAllergy: (id: string) =>
      request<void>(`/users/me/allergies/${id}`, { method: "DELETE" }),
    exportData: () => request<{ export: Record<string, unknown> }>("/users/me/export"),
    deleteAccount: (password: string) =>
      request<void>("/users/me", { method: "DELETE", body: JSON.stringify({ password }) }),

    /* recipes */
    recipes: (params: Record<string, string | number | undefined> = {}) => {
      const query = new URLSearchParams();
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined && value !== "") query.set(key, String(value));
      });
      const suffix = query.toString();
      return request<RecipeListResponse>(`/recipes${suffix ? `?${suffix}` : ""}`);
    },
    recipe: (id: string) => request<RecipeDetail>(`/recipes/${id}`),
    searchByIngredients: (payload: {
      ingredients: string[];
      limit?: number;
      max_minutes?: number;
      include_pantry?: boolean;
      meal_type?: string;
    }) => request<IngredientSearchResponse>("/recipes/search-by-ingredients", json(payload)),
    generateRecipe: (payload: { prompt: string; servings?: number; max_minutes?: number }) =>
      request<RecipeDetail>("/recipes/generate", json(payload)),
    saveRecipe: (id: string) => request<void>(`/recipes/${id}/save`, { method: "POST" }),
    unsaveRecipe: (id: string) => request<void>(`/recipes/${id}/save`, { method: "DELETE" }),
    rateRecipe: (id: string, rating: number) =>
      request<{ average_rating: number | null; rating_count: number }>(
        `/recipes/${id}/rate`,
        json({ rating }),
      ),
    savedRecipes: () => request<RecipeSummary[]>("/recipes/saved"),

    /* recommendations */
    recommendations: (params: { limit?: number; meal_type?: string; max_minutes?: number } = {}) => {
      const query = new URLSearchParams();
      Object.entries(params).forEach(([key, value]) => {
        if (value !== undefined) query.set(key, String(value));
      });
      const suffix = query.toString();
      return request<RecommendationResponse>(`/recommendations${suffix ? `?${suffix}` : ""}`);
    },
    feedback: (payload: { recipe_id?: string; event: string; score?: number }) =>
      request<{ recorded: boolean }>("/recommendations/feedback", json(payload)),
    resetPersonalization: () => request<{ ok: boolean }>("/recommendations/reset", { method: "POST" }),

    /* nutrition */
    calculateNutrition: (payload: {
      items: { food: string; grams?: number; quantity?: number; unit?: string }[];
      servings?: number;
    }) => request<NutritionResult>("/nutrition/calculate", json(payload)),
    dailyNutrition: (date?: string) =>
      request<DailyNutrition>(`/nutrition/daily${date ? `?date=${date}` : ""}`),
    weeklyNutrition: (start?: string) =>
      request<WeeklyNutrition>(`/nutrition/weekly${start ? `?start=${start}` : ""}`),

    /* meal plans */
    mealPlans: (start?: string, end?: string) => {
      const query = new URLSearchParams();
      if (start) query.set("start", start);
      if (end) query.set("end", end);
      const suffix = query.toString();
      return request<MealPlan[]>(`/meal-plans${suffix ? `?${suffix}` : ""}`);
    },
    currentPlan: () => request<MealPlan | null>("/meal-plans/current"),
    createMealPlan: (payload: {
      start_date: string;
      days: number;
      meal_types: string[];
      name?: string;
    }) => request<MealPlan>("/meal-plans", json(payload)),
    updateMealPlanItem: (
      planId: string,
      itemId: string,
      payload: { servings?: number; is_completed?: boolean; recipe_id?: string },
    ) =>
      request<MealPlan>(`/meal-plans/${planId}/items/${itemId}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      }),
    deleteMealPlan: (planId: string) => request<void>(`/meal-plans/${planId}`, { method: "DELETE" }),
    deleteMealPlanItem: (planId: string, itemId: string) =>
      request<MealPlan>(`/meal-plans/${planId}/items/${itemId}`, { method: "DELETE" }),
    groceryFromPlan: (planId: string) =>
      request<GroceryList>(`/meal-plans/${planId}/grocery-list`, { method: "POST" }),

    /* pantry */
    pantry: () => request<PantryItem[]>("/pantry/items"),
    addPantryItem: (payload: {
      name: string;
      quantity: number;
      unit: string;
      expiry_date?: string | null;
      purchase_date?: string | null;
      low_stock_threshold?: number | null;
    }) => request<PantryItem>("/pantry/items", json(payload)),
    updatePantryItem: (id: string, payload: Record<string, unknown>) =>
      request<PantryItem>(`/pantry/items/${id}`, { method: "PUT", body: JSON.stringify(payload) }),
    deletePantryItem: (id: string) =>
      request<void>(`/pantry/items/${id}`, { method: "DELETE" }),
    pantryAlerts: () => request<PantryAlerts>("/pantry/alerts"),
    pantrySuggestions: () =>
      request<{ recipe: RecipeSummary; coverage: number; missing_ingredients: string[] }[]>(
        "/pantry/suggestions",
      ),

    /* grocery */
    groceryLists: () => request<GroceryListSummary[]>("/grocery-lists"),
    groceryList: (id: string) => request<GroceryList>(`/grocery-lists/${id}`),
    createGroceryList: (payload: { name?: string; meal_plan_id?: string }) =>
      request<GroceryList>("/grocery-lists", json(payload)),
    addGroceryItem: (
      listId: string,
      payload: { name: string; quantity: number; unit: string; category?: string },
    ) => request<GroceryList>(`/grocery-lists/${listId}/items`, json(payload)),
    updateGroceryItem: (listId: string, itemId: string, payload: { is_purchased?: boolean }) =>
      request<GroceryList>(`/grocery-lists/${listId}/items/${itemId}`, {
        method: "PUT",
        body: JSON.stringify(payload),
      }),
    deleteGroceryItem: (listId: string, itemId: string) =>
      request<GroceryList>(`/grocery-lists/${listId}/items/${itemId}`, { method: "DELETE" }),
    deleteGroceryList: (listId: string) =>
      request<void>(`/grocery-lists/${listId}`, { method: "DELETE" }),

    /* chat */
    conversations: () =>
      request<{ items: ConversationSummary[] }>("/chat/conversations"),
    conversation: (id: string) => request<ConversationDetail>(`/chat/conversations/${id}`),
    renameConversation: (id: string, title: string) =>
      request<ConversationSummary>(`/chat/conversations/${id}`, {
        method: "PATCH",
        body: JSON.stringify({ title }),
      }),
    deleteConversation: (id: string) =>
      request<void>(`/chat/conversations/${id}`, { method: "DELETE" }),
    chatSuggestions: () => request<{ suggestions: string[] }>("/chat/suggestions"),
    saveRecipeFromChat: (
      conversationId: string,
      payload: {
        name: string;
        description: string;
        cuisine: string;
        servings: number;
        ingredients: string[];
        steps: string[];
      },
    ) =>
      request<RecipeDetail>(`/chat/conversations/${conversationId}/save-recipe`, json(payload)),
    sendMessage: (payload: { message: string; conversation_id?: string; use_pantry?: boolean }) =>
      request<ChatResponse>("/chat/messages", json(payload)),

    /** Streaming chat. Yields parsed SSE frames until `done` or `error`. */
    async *streamChat(payload: {
      message: string;
      conversation_id?: string;
      use_pantry?: boolean;
    }): AsyncGenerator<SseEvent> {
      const response = await raw("/chat/stream", json(payload));
      if (!response.ok || !response.body) {
        const error = await parse<never>(response).catch((err: ApiError) => {
          throw err;
        });
        void error;
        return;
      }
      const reader = response.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const frames = buffer.split("\n\n");
        buffer = frames.pop() ?? "";
        for (const frame of frames) {
          const lines = frame.split("\n");
          const eventLine = lines.find((line) => line.startsWith("event:"));
          const dataLine = lines.find((line) => line.startsWith("data:"));
          if (!dataLine) continue;
          try {
            yield {
              event: eventLine ? eventLine.slice(6).trim() : "message",
              data: JSON.parse(dataLine.slice(5).trim()),
            };
          } catch {
            continue;
          }
        }
      }
    },

    /* notifications */
    notifications: (state?: "scheduled" | "sent") =>
      request<AppNotification[]>(`/notifications${state ? `?state=${state}` : ""}`),
    notificationPreferences: () => request<NotificationPreference>("/notifications/preferences"),
    updateNotificationPreferences: (payload: Partial<NotificationPreference>) =>
      request<NotificationPreference>("/notifications/preferences", {
        method: "PUT",
        body: JSON.stringify(payload),
      }),
    registerDevice: (token: string, platform: "web" | "android" | "ios") =>
      request<{ id: string }>("/notifications/devices", json({ token, platform })),
    sendTestNotification: () => request<AppNotification>("/notifications/test", { method: "POST" }),
    cancelNotification: (id: string) =>
      request<void>(`/notifications/${id}`, { method: "DELETE" }),

    /* vision */
    analyzeImage: async (file: Blob) => {
      const form = new FormData();
      form.append("file", file);
      return request<VisionAnalysis>("/food-recognition/analyze", { method: "POST", body: form });
    },
    confirmImage: (uploadId: string, confirmed: string[]) =>
      request<VisionAnalysis>(`/food-recognition/${uploadId}/confirm`, json({ confirmed })),

    /* cooking */
    startCooking: (payload: { recipe_id: string; servings: number }) =>
      request<CookingSession>("/cooking/sessions", json(payload)),
    cookingSession: (id: string) => request<CookingSession>(`/cooking/sessions/${id}`),
    updateCookingSession: (
      id: string,
      payload: { current_step?: number; completed_steps?: number[] },
    ) =>
      request<CookingSession>(`/cooking/sessions/${id}`, {
        method: "PATCH",
        body: JSON.stringify(payload),
      }),
    askCookChef: (id: string, question: string) =>
      request<{ answer: string; citations: unknown[] }>(`/cooking/sessions/${id}/ask`, {
        method: "POST",
        body: JSON.stringify({ question }),
      }),
    completeCooking: (id: string) =>
      request<{ ok: boolean }>(`/cooking/sessions/${id}/complete`, { method: "POST" }),

    /* dashboard */
    dashboard: () => request<DashboardData>("/dashboard"),
  };
}

export type ApiClient = ReturnType<typeof createApiClient>;
