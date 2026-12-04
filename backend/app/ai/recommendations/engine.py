"""Transparent hybrid recommendation scoring.

Every component is normalised to 0..1 and combined with documented weights. The API returns the
component breakdown so a user (or a reviewer) can see *why* something ranked first. Hard safety
filters are applied by the caller before scoring — this module never decides whether a recipe is
safe.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from app.nutrition.units import normalise_name

DIFFICULTY_RANK = {"easy": 0, "medium": 1, "hard": 2}
SKILL_RANK = {"beginner": 0, "intermediate": 1, "advanced": 2, "professional": 3}


@dataclass(frozen=True)
class RecommendationWeights:
    ingredient_compatibility: float = 0.30
    nutrition_suitability: float = 0.20
    user_preference: float = 0.20
    time_suitability: float = 0.15
    budget_suitability: float = 0.10
    popularity: float = 0.05

    def total(self) -> float:
        return (
            self.ingredient_compatibility
            + self.nutrition_suitability
            + self.user_preference
            + self.time_suitability
            + self.budget_suitability
            + self.popularity
        )

    def as_dict(self) -> dict[str, float]:
        return {
            "ingredient_compatibility": self.ingredient_compatibility,
            "nutrition_suitability": self.nutrition_suitability,
            "user_preference": self.user_preference,
            "time_suitability": self.time_suitability,
            "budget_suitability": self.budget_suitability,
            "popularity": self.popularity,
        }


DEFAULT_WEIGHTS = RecommendationWeights()


@dataclass
class RecommendationContext:
    available_ingredients: set[str] = field(default_factory=set)
    preferred_cuisines: list[str] = field(default_factory=list)
    dietary_pattern: str = "omnivore"
    meal_type: str | None = None
    max_minutes: int | None = None
    remaining_targets: dict[str, float] = field(default_factory=dict)
    budget_per_serving: float | None = None
    skill: str = "beginner"
    weights: RecommendationWeights = DEFAULT_WEIGHTS


@dataclass
class ScoredRecipe:
    recipe: object
    score: float
    components: dict[str, float]
    reasons: list[str]
    matched_ingredients: list[str]
    missing_ingredients: list[str]


def _ingredient_names(recipe) -> list[str]:
    return [normalise_name(getattr(i, "name", str(i))) for i in getattr(recipe, "ingredients", [])]


def ingredient_compatibility(recipe, available: set[str]) -> tuple[float, list[str], list[str]]:
    names = [name for name in _ingredient_names(recipe) if name]
    if not names:
        return 0.0, [], []
    required = [
        normalise_name(getattr(i, "name", str(i)))
        for i in getattr(recipe, "ingredients", [])
        if not getattr(i, "optional", False)
    ] or names
    matched = [n for n in required if n in available]
    # partial credit for word-level overlap ("cherry tomato" vs "tomato")
    partial = [
        n
        for n in required
        if n not in matched and any(word in available for word in n.split() if len(word) > 2)
    ]
    score = min(1.0, (len(matched) + 0.5 * len(partial)) / len(required))
    missing = [n for n in required if n not in matched and n not in partial]
    return score, matched + partial, missing


def nutrition_suitability(recipe, targets: dict[str, float]) -> float:
    if not targets:
        return 0.5  # neutral when the user has no targets
    nutrition = getattr(recipe, "nutrition", None)
    per_serving = nutrition.per_serving if nutrition else {}
    calories = float(per_serving.get("calories") or 0)
    protein = float(per_serving.get("protein_g") or 0)
    target_cal = float(targets.get("calories") or 0)
    target_protein = float(targets.get("protein_g") or 0)
    scores: list[float] = []
    if target_cal > 0 and calories > 0:
        # best when the meal covers 25-40% of the daily calorie target
        share = calories / target_cal
        scores.append(max(0.0, 1.0 - abs(share - 0.33) / 0.33))
    if target_protein > 0 and protein > 0:
        share = protein / target_protein
        scores.append(min(1.0, share / 0.33))
    return round(sum(scores) / len(scores), 3) if scores else 0.5


def user_preference(recipe, ctx: RecommendationContext) -> float:
    score = 0.0
    parts = 0.0
    cuisines = [normalise_name(c) for c in ctx.preferred_cuisines]
    if cuisines:
        parts += 1
        if normalise_name(getattr(recipe, "cuisine", "")) in cuisines:
            score += 1.0
        elif getattr(recipe, "cuisine", "") == "global":
            score += 0.4
    if ctx.meal_type:
        parts += 1
        meal_types = [normalise_name(str(m)) for m in getattr(recipe, "meal_types", [])]
        if ctx.meal_type in meal_types:
            score += 1.0
    parts += 1
    difficulty = DIFFICULTY_RANK.get(getattr(recipe, "difficulty", "easy"), 1)
    skill = SKILL_RANK.get(ctx.skill, 0)
    score += 1.0 if difficulty <= skill else max(0.0, 0.5 - 0.25 * (difficulty - skill))
    return round(min(1.0, score / parts), 3) if parts else 0.5


def time_suitability(recipe, max_minutes: int | None) -> float:
    total = getattr(recipe, "total_minutes", None)
    if total is None:
        total = int(getattr(recipe, "prep_minutes", 0)) + int(getattr(recipe, "cook_minutes", 0))
    if not max_minutes:
        return 0.5
    if total <= max_minutes:
        return 1.0
    return max(0.0, 1.0 - (total - max_minutes) / max(max_minutes, 1))


def budget_suitability(recipe, budget_per_serving: float | None) -> float:
    cost = getattr(recipe, "estimated_cost_per_serving", None)
    if cost is None or not budget_per_serving or budget_per_serving <= 0:
        return 0.5
    if cost <= budget_per_serving:
        return 1.0
    return max(0.0, 1.0 - (cost - budget_per_serving) / budget_per_serving)


def popularity(recipe) -> float:
    count = int(getattr(recipe, "rating_count", 0) or 0)
    total = int(getattr(recipe, "rating_sum", 0) or 0)
    # Bayesian average against a neutral prior of 3.5 with weight 5
    return round(((total + 3.5 * 5) / (count + 5)) / 5.0, 3)


def score_recipe(recipe, ctx: RecommendationContext) -> ScoredRecipe:
    weights = ctx.weights
    ingredient_score, matched, missing = ingredient_compatibility(recipe, ctx.available_ingredients)
    components = {
        "ingredient_compatibility": round(ingredient_score, 3),
        "nutrition_suitability": nutrition_suitability(recipe, ctx.remaining_targets),
        "user_preference": user_preference(recipe, ctx),
        "time_suitability": round(time_suitability(recipe, ctx.max_minutes), 3),
        "budget_suitability": round(budget_suitability(recipe, ctx.budget_per_serving), 3),
        "popularity": popularity(recipe),
    }
    total_weight = weights.total() or 1.0
    score = sum(
        getattr(weights, key) * value for key, value in components.items()
    ) / total_weight

    reasons: list[str] = []
    if components["ingredient_compatibility"] >= 0.6:
        reasons.append("You already have most of the ingredients")
    if components["user_preference"] >= 0.7:
        reasons.append("Matches your cuisine and skill preferences")
    if components["time_suitability"] >= 0.9 and ctx.max_minutes:
        reasons.append(f"Ready within {ctx.max_minutes} minutes")
    if components["budget_suitability"] >= 0.9 and ctx.budget_per_serving:
        reasons.append("Within your per-serving budget")
    if components["nutrition_suitability"] >= 0.7:
        reasons.append("Fits your nutrition targets")
    if components["popularity"] >= 0.8:
        reasons.append("Highly rated by other cooks")

    return ScoredRecipe(
        recipe=recipe,
        score=round(min(1.0, score), 4),
        components=components,
        reasons=reasons or ["Fits your saved preferences"],
        matched_ingredients=matched,
        missing_ingredients=missing,
    )


def rank(recipes, ctx: RecommendationContext, limit: int = 10) -> list[ScoredRecipe]:
    scored = [score_recipe(recipe, ctx) for recipe in recipes]
    scored.sort(key=lambda item: (-item.score, getattr(item.recipe, "name", "")))
    return scored[:limit]
