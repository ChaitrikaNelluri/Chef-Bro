import { z } from "zod";

/* ------------------------------------------------------------------ */
/* Auth & profile                                                      */
/* ------------------------------------------------------------------ */

export const loginSchema = z.object({
  email: z.string().email("Enter a valid email"),
  password: z.string().min(1, "Enter your password"),
});
export type LoginInput = z.infer<typeof loginSchema>;

export const registerSchema = z.object({
  email: z.string().email("Enter a valid email"),
  password: z.string().min(8, "Use at least 8 characters").max(72, "Maximum 72 characters"),
  display_name: z.string().min(1, "Tell us what to call you").max(80),
});
export type RegisterInput = z.infer<typeof registerSchema>;

export const onboardingSchema = z.object({
  display_name: z.string().min(1).max(80),
  age: z.coerce.number().int().min(13).max(120).optional(),
  cooking_experience: z.enum(["beginner", "intermediate", "advanced", "professional"]),
  household_size: z.coerce.number().int().min(1).max(20),
  daily_food_budget: z.coerce.number().min(0).max(100000).optional(),
  currency: z.string().length(3),
  fitness_goal: z.enum(["lose_weight", "maintain", "gain_muscle", "eat_healthier", "manage_condition"]),
  timezone: z.string().min(1),
  dietary_pattern: z.enum([
    "omnivore",
    "vegetarian",
    "vegan",
    "pescatarian",
    "eggetarian",
    "halal",
    "kosher",
    "jain",
  ]),
  preferred_cuisines: z.array(z.string()).max(8),
  excluded_ingredients: z.array(z.string()).max(30),
  allergies: z.array(z.string()).max(20),
  max_prep_minutes: z.coerce.number().int().min(5).max(480),
  calories_target: z.coerce.number().int().min(800).max(6000).optional(),
  protein_target: z.coerce.number().int().min(0).max(400).optional(),
});
export type OnboardingInput = z.infer<typeof onboardingSchema>;

export interface Tokens {
  access_token: string;
  token_type: "bearer";
  expires_in: number;
  refresh_token: string;
}

export interface PublicUser {
  id: string;
  email: string;
  created_at: string;
}

export interface Profile {
  display_name: string;
  age: number | null;
  cooking_experience: string;
  household_size: number;
  daily_food_budget: number | null;
  currency: string;
  fitness_goal: string;
  timezone: string;
  preferred_meal_times: Record<string, string>;
  onboarding_completed: boolean;
}

export interface Preferences {
  dietary_pattern: string;
  preferred_cuisines: string[];
  excluded_ingredients: string[];
  max_prep_minutes: number;
  nutrition_targets: Record<string, number>;
  personalization_enabled: boolean;
}

export interface Allergy {
  id: string;
  ingredient_name: string;
  severity: "strict" | "moderate" | "mild";
  note: string | null;
}

export interface Me {
  id: string;
  email: string;
  created_at: string;
  profile: Profile;
  preferences: Preferences;
  allergies: Allergy[];
}

/* ------------------------------------------------------------------ */
/* Recipes & nutrition                                                 */
/* ------------------------------------------------------------------ */

export interface NutritionBrief {
  per_serving: Record<string, number>;
  coverage: number;
}

export interface RecipeIngredient {
  id: string;
  name: string;
  quantity: number;
  unit: string;
  grams: number;
  optional: boolean;
}

export interface RecipeStep {
  text: string;
  duration_seconds: number | null;
  tip: string | null;
}

export interface RecipeSummary {
  id: string;
  name: string;
  slug: string;
  description: string;
  cuisine: string;
  meal_types: string[];
  diet_tags: string[];
  prep_minutes: number;
  cook_minutes: number;
  total_minutes: number;
  difficulty: string;
  servings: number;
  allergens: string[];
  image_url: string | null;
  average_rating: number | null;
  rating_count: number;
  is_generated: boolean;
  estimated_cost_per_serving: number | null;
  nutrition: NutritionBrief | null;
  is_saved: boolean;
}

export interface RecipeDetail extends RecipeSummary {
  ingredients: RecipeIngredient[];
  steps: RecipeStep[];
  storage_instructions: string;
  source: string;
}

export interface RecipeListResponse {
  items: RecipeSummary[];
  total: number;
  limit: number;
  offset: number;
}

export interface IngredientMatch {
  recipe: RecipeSummary;
  match_score: number;
  matched_ingredients: string[];
  missing_ingredients: string[];
}

export interface IngredientSearchResponse {
  items: IngredientMatch[];
  provided_ingredients: string[];
  blocked_by_allergy: string[];
}

export interface Recommendation {
  recipe: RecipeSummary;
  score: number;
  components: Record<string, number>;
  reasons: string[];
  matched_ingredients: string[];
  missing_ingredients: string[];
}

export interface RecommendationResponse {
  items: Recommendation[];
  weights: Record<string, number>;
  weights_total: number;
  context: Record<string, unknown>;
}

export interface NutritionResult {
  totals: Record<string, number>;
  per_serving: Record<string, number>;
  units: Record<string, string>;
  coverage: number;
  missing: string[];
  approximate: boolean;
  servings: number;
  total_grams: number;
}

export interface MealNutrition {
  meal_type: string;
  recipe_id: string | null;
  name: string;
  servings: number;
  nutrients: Record<string, number>;
}

export interface DailyNutrition {
  date: string;
  totals: Record<string, number>;
  targets: Record<string, number>;
  remaining: Record<string, number>;
  meals: MealNutrition[];
  coverage: number;
}

export interface WeeklyNutrition {
  start: string;
  days: DailyNutrition[];
  averages: Record<string, number>;
}

/* ------------------------------------------------------------------ */
/* Kitchen                                                             */
/* ------------------------------------------------------------------ */

export interface PantryItem {
  id: string;
  name: string;
  quantity: number;
  unit: string;
  purchase_date: string | null;
  expiry_date: string | null;
  low_stock_threshold: number | null;
  consumed_at: string | null;
  expires_in_days: number | null;
  is_expired: boolean;
  is_low_stock: boolean;
  category: string;
}

export interface PantryAlerts {
  expiring_soon: PantryItem[];
  expired: PantryItem[];
  low_stock: PantryItem[];
}

export interface MealPlanItem {
  id: string;
  plan_date: string;
  meal_type: "breakfast" | "lunch" | "dinner" | "snack";
  servings: number;
  is_completed: boolean;
  recipe: RecipeSummary;
}

export interface MealPlan {
  id: string;
  name: string;
  start_date: string;
  end_date: string;
  status: string;
  items: MealPlanItem[];
  nutrition_preview: Record<string, number>;
}

export interface GroceryItem {
  id: string;
  name: string;
  quantity: number;
  unit: string;
  category: string;
  is_purchased: boolean;
  estimated_cost: number | null;
}

export interface GroceryList {
  id: string;
  name: string;
  status: string;
  meal_plan_id: string | null;
  groups: Record<string, GroceryItem[]>;
  item_count: number;
  purchased_count: number;
  estimated_total: number;
}

export interface GroceryListSummary {
  id: string;
  name: string;
  status: string;
  item_count: number;
  purchased_count: number;
}

/* ------------------------------------------------------------------ */
/* Chat                                                                */
/* ------------------------------------------------------------------ */

export interface Citation {
  chunk_id: string;
  document: string;
  section: string;
  source: string;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant" | "tool";
  content: string;
  citations: Citation[];
  tool_calls: { name: string; status: string }[];
  tokens: number;
  created_at: string;
}

export interface ConversationSummary {
  id: string;
  title: string;
  last_message_at: string | null;
  message_count: number;
  preview: string;
}

export interface ConversationDetail {
  id: string;
  title: string;
  created_at: string;
  messages: ChatMessage[];
}

export interface ChatResponse {
  conversation_id: string;
  message: ChatMessage;
  suggested_followups: string[];
}

/* ------------------------------------------------------------------ */
/* Notifications, vision, cooking                                      */
/* ------------------------------------------------------------------ */

export interface NotificationPreference {
  enabled: boolean;
  categories: Record<string, boolean>;
  quiet_hours_start: string;
  quiet_hours_end: string;
  timezone: string;
}

export interface AppNotification {
  id: string;
  category: string;
  title: string;
  body: string;
  scheduled_for: string;
  sent_at: string | null;
  status: string;
  payload: Record<string, unknown>;
}

export interface IngredientCandidate {
  name: string;
  confidence: number;
  note: string | null;
}

export interface VisionAnalysis {
  upload_id: string;
  candidates: IngredientCandidate[];
  uncertainties: string[];
  suggested_recipes: RecipeSummary[];
  disclaimer: string;
}

export interface CookingSession {
  id: string;
  recipe_id: string;
  recipe_name: string;
  servings: number;
  current_step: number;
  completed_steps: number[];
  status: string;
  steps: {
    index: number;
    text: string;
    duration_seconds: number | null;
    tip: string | null;
    ingredients: string[];
  }[];
  checklist: { ingredient: string; quantity: number; unit: string; optional: boolean }[];
  total_steps: number;
}

export interface DashboardData {
  greeting: { name: string; message: string; onboarding_completed: boolean };
  today: string;
  plan: MealPlan | null;
  nutrition: DailyNutrition;
  pantry: { count: number; expiring_soon: number; expired: number; low_stock: number };
  recommendations: Recommendation[];
  reminders: AppNotification[];
  grocery: { open_lists: number; latest: { id: string; name: string; items: number } | null };
  saved_recipes: RecipeSummary[];
}

export interface ApiErrorBody {
  error: { code: string; message: string; details?: Record<string, unknown> };
}

export const CUISINES = [
  "indian",
  "south-indian",
  "indo-chinese",
  "asian",
  "mediterranean",
  "italian",
  "global",
] as const;

export const DIETARY_PATTERNS = [
  "omnivore",
  "vegetarian",
  "vegan",
  "pescatarian",
  "eggetarian",
  "halal",
  "kosher",
  "jain",
] as const;

export const MEAL_TYPES = ["breakfast", "lunch", "snack", "dinner"] as const;

export const COMMON_ALLERGENS = [
  "peanut",
  "tree nut",
  "milk",
  "dairy",
  "egg",
  "gluten",
  "soy",
  "sesame",
  "fish",
  "shellfish",
  "mustard",
] as const;
