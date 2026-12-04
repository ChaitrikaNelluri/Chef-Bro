# Database design

PostgreSQL 16 with `pgvector`. All primary keys are UUID v4 (`gen_random_uuid()`), all timestamps
are `timestamptz` stored in UTC, and every user-owned table carries `user_id` with `ON DELETE CASCADE`
so account deletion is a single statement.

## ER diagram

```mermaid
erDiagram
  users ||--|| user_profiles : has
  users ||--|| user_preferences : has
  users ||--o{ user_allergies : declares
  users ||--o{ refresh_tokens : holds
  users ||--o{ conversations : owns
  users ||--o{ pantry_items : stocks
  users ||--o{ meal_plans : plans
  users ||--o{ meal_logs : logs
  users ||--o{ grocery_lists : writes
  users ||--o{ notifications : receives
  users ||--|| notification_preferences : configures
  users ||--o{ device_tokens : registers
  users ||--o{ recipe_ratings : rates
  users ||--o{ saved_recipes : saves
  users ||--o{ cooking_history : cooks
  users ||--o{ image_uploads : uploads
  users ||--o{ recommendation_events : generates

  conversations ||--o{ chat_messages : contains

  recipes ||--o{ recipe_ingredients : lists
  recipes ||--|| recipe_nutrition : caches
  recipes ||--o{ recipe_ratings : receives
  recipes ||--o{ meal_plan_items : scheduled_in
  recipes ||--o{ saved_recipes : bookmarked
  recipes ||--o{ cooking_history : cooked_as

  foods ||--o{ food_nutrients : has
  foods ||--o{ recipe_ingredients : referenced_by
  foods ||--o{ pantry_items : stocked_as
  foods ||--o{ grocery_list_items : resolved_to

  meal_plans ||--o{ meal_plan_items : contains
  grocery_lists ||--o{ grocery_list_items : contains

  knowledge_documents ||--o{ knowledge_chunks : split_into
```

## Tables

### Identity

| Table | Key columns | Notes |
| --- | --- | --- |
| `users` | `email` (unique, citext-lowered), `password_hash`, `is_active`, `token_version`, `deleted_at` | `token_version` invalidates all tokens on logout-all or password reset |
| `refresh_tokens` | `user_id`, `token_hash` (unique), `family_id`, `expires_at`, `revoked_at` | raw token never stored |
| `password_reset_tokens` | `user_id`, `token_hash`, `expires_at`, `used_at` | single use |
| `user_profiles` | `user_id` PK/FK, `display_name`, `age`, `cooking_experience`, `household_size`, `daily_food_budget`, `fitness_goal`, `timezone`, `preferred_meal_times` JSONB, `onboarding_completed` | no address/phone/ID data is collected |
| `user_preferences` | `user_id` PK/FK, `dietary_pattern`, `preferred_cuisines` JSONB, `excluded_ingredients` JSONB, `max_prep_minutes`, `nutrition_targets` JSONB, `personalization_enabled` | |
| `user_allergies` | `user_id`, `ingredient_name` (normalised lower), `severity`, unique(`user_id`,`ingredient_name`) | read by the safety filter on every recommendation and chat tool call |

### Conversation

| Table | Key columns |
| --- | --- |
| `conversations` | `user_id`, `title`, `last_message_at`, `archived_at` |
| `chat_messages` | `conversation_id`, `role` (`user`/`assistant`/`tool`), `content`, `tool_calls` JSONB, `citations` JSONB, `created_at` |

Index: `(conversation_id, created_at)`. Messages are paginated, never bulk-loaded.

### Catalogue and composition

| Table | Key columns | Notes |
| --- | --- | --- |
| `foods` | `name` (unique), `aliases` JSONB, `category`, `grams_per_unit` JSONB, `edible_portion`, `source` | canonical ingredient vocabulary bridging recipes, pantry and composition data |
| `food_nutrients` | `food_id`, `nutrient` enum-ish string, `amount_per_100g`, `unit`, `source`, unique(`food_id`,`nutrient`) | the only source of truth for nutrition numbers |
| `recipes` | `name`, `slug` (unique), `description`, `cuisine`, `meal_types` JSONB, `prep_minutes`, `cook_minutes`, `difficulty`, `servings`, `steps` JSONB, `storage_instructions`, `allergens` JSONB, `diet_tags` JSONB, `image_url`, `source`, `is_generated`, `created_by` | `created_by` null = curated seed |
| `recipe_ingredients` | `recipe_id`, `food_id` (nullable), `name`, `quantity`, `unit`, `grams`, `optional`, `position` | `grams` precomputed at seed time from quantity×unit |
| `recipe_nutrition` | `recipe_id` PK/FK, `per_serving` JSONB, `coverage`, `computed_at` | cache; recomputed when ingredients change |
| `recipe_ratings` | `recipe_id`, `user_id`, `rating` 1–5, unique pair |
| `saved_recipes` | `recipe_id`, `user_id`, unique pair, `created_at` |

Indexes: `recipes(cuisine)`, `recipes(difficulty)`, GIN on `meal_types`, GIN on `diet_tags`,
trigram index on `recipes.name` when `pg_trgm` is available.

### Kitchen operations

| Table | Key columns | Notes |
| --- | --- | --- |
| `pantry_items` | `user_id`, `food_id`, `name`, `quantity`, `unit`, `purchase_date`, `expiry_date`, `low_stock_threshold`, `consumed_at` | expiry is never guessed; null unless the user supplied it |
| `meal_plans` | `user_id`, `name`, `start_date`, `end_date`, `status` | unique(`user_id`,`start_date`,`end_date`,`name`) prevents duplicates |
| `meal_plan_items` | `plan_id`, `plan_date`, `meal_type`, `recipe_id`, `servings`, `is_completed`, unique(`plan_id`,`plan_date`,`meal_type`,`recipe_id`) | |
| `meal_logs` | `user_id`, `log_date`, `meal_type`, `recipe_id`, `servings`, `nutrients` JSONB | snapshot so history stays stable |
| `grocery_lists` | `user_id`, `name`, `meal_plan_id`, `status` |
| `grocery_list_items` | `list_id`, `food_id`, `name`, `quantity`, `unit`, `category`, `is_purchased`, `estimated_cost` | unique(`list_id`,`name`,`unit`) merges duplicates |

### Engagement

| Table | Key columns |
| --- | --- |
| `notifications` | `user_id`, `category`, `title`, `body`, `scheduled_for`, `sent_at`, `status` (`scheduled`/`sent`/`outbox`/`failed`/`cancelled`), `payload` JSONB, `attempts` |
| `notification_preferences` | `user_id` PK, `enabled`, `categories` JSONB, `quiet_hours_start`, `quiet_hours_end`, `timezone`, `grocery_reminder_weekday` |
| `device_tokens` | `user_id`, `platform`, `token` (unique), `is_active`, `last_seen_at` |
| `cooking_history` | `user_id`, `recipe_id`, `steps_completed`, `duration_seconds`, `completed_at` |
| `image_uploads` | `user_id`, `storage_key`, `mime_type`, `size_bytes`, `kind`, `analysis` JSONB |
| `recommendation_events` | `user_id`, `recipe_id`, `event` (`view`/`save`/`rate`/`cook`/`reject`/`accept`), `score`, `context` JSONB |

### Knowledge base

| Table | Key columns |
| --- | --- |
| `knowledge_documents` | `title`, `source`, `license`, `category`, `revision_date`, `content_hash` (unique) |
| `knowledge_chunks` | `document_id`, `chunk_index`, `section`, `content`, `embedding` `vector(384)`, `token_estimate`, unique(`document_id`,`chunk_index`) |

IVFFlat index on `knowledge_chunks.embedding` (`vector_cosine_ops`, 100 lists).

## Design notes

- **Why `foods` + `food_nutrients` instead of nutrient columns on recipes:** composition data is
  per-food and per-100 g, sourced externally and refreshed independently of recipes. Summing rows
  keeps provenance on every number.
- **Why `recipe_nutrition` is a cache:** recomputing joins on every list endpoint would dominate
  latency. The cache carries `computed_at` and `coverage`, and a recalculation job invalidates it.
- **Why interaction events are append-only:** collaborative filtering and the research harness need
  history, not a mutable "last seen" column. Personalisation reset deletes these rows.
- **Soft delete:** `users.deleted_at` plus a scheduled hard-delete job after 30 days; all child rows
  cascade at hard deletion. `GET /users/me/export` returns a JSON bundle first.
- **Multi-tenancy:** every repository method that returns user data takes `user_id` as a required
  argument. There is no "get by id" without a scope, which makes cross-tenant reads a type/runtime
  error rather than a code-review question.
