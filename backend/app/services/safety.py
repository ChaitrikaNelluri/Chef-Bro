"""Safety filters.

Allergies are a hard constraint enforced in application code over structured data, never a
prompt instruction. `allergen_terms()` expands a declared allergy into the ingredient words it
covers; `recipe_conflicts()` is used by search, recommendations, meal planning and the chat
tools alike, so every path that surfaces a recipe goes through the same check.
"""

from __future__ import annotations

from collections.abc import Iterable, Sequence
from typing import Protocol

from app.nutrition.units import normalise_name

# Declared allergen -> ingredient words that imply it. Conservative on purpose: a false
# positive hides a recipe, a false negative can harm someone.
ALLERGEN_TERMS: dict[str, tuple[str, ...]] = {
    "peanut": ("peanut", "peanuts", "groundnut", "groundnuts", "satay"),
    "tree nut": (
        "almond", "cashew", "pistachio", "walnut", "pecan", "hazelnut", "macadamia",
        "brazil nut", "pine nut", "chestnut",
    ),
    "nuts": ("almond", "cashew", "pistachio", "walnut", "pecan", "hazelnut", "peanut"),
    "milk": (
        "milk", "dairy", "butter", "ghee", "cream", "cheese", "paneer", "yogurt", "curd",
        "khoya", "condensed milk", "whey",
    ),
    "dairy": ("milk", "butter", "ghee", "cream", "cheese", "paneer", "yogurt", "curd", "whey"),
    "egg": ("egg", "eggs", "mayonnaise", "albumen"),
    "gluten": (
        "wheat", "flour", "maida", "atta", "bread", "pasta", "noodle", "semolina", "rava",
        "barley", "rye", "couscous", "seitan",
    ),
    "wheat": ("wheat", "flour", "maida", "atta", "bread", "semolina", "rava", "couscous"),
    "soy": ("soy", "soya", "tofu", "tempeh", "edamame", "miso", "soy sauce"),
    "sesame": ("sesame", "til", "tahini", "gingelly"),
    "mustard": ("mustard", "rai", "sarson"),
    "fish": ("fish", "salmon", "tuna", "cod", "tilapia", "anchovy", "sardine", "mackerel", "pomfret"),
    "shellfish": ("shrimp", "prawn", "crab", "lobster", "mussel", "clam", "oyster", "scallop"),
    "celery": ("celery",),
    "lupin": ("lupin",),
    "mollusc": ("squid", "octopus", "mussel", "clam", "oyster"),
}

NON_VEGETARIAN = {
    "chicken", "beef", "pork", "lamb", "mutton", "goat", "fish", "salmon", "tuna", "prawn",
    "shrimp", "crab", "anchovy", "sardine", "bacon", "ham", "sausage", "gelatin", "lard",
}
NON_VEGAN = NON_VEGETARIAN | {
    "milk", "butter", "ghee", "cream", "cheese", "paneer", "yogurt", "curd", "egg", "honey",
    "whey", "mayonnaise",
}
NON_PESCATARIAN = NON_VEGETARIAN - {
    "fish", "salmon", "tuna", "prawn", "shrimp", "crab", "anchovy", "sardine",
}
JAIN_FORBIDDEN = {"onion", "garlic", "potato", "carrot", "radish", "beetroot", "ginger"}


class HasIngredients(Protocol):
    name: str
    allergens: Sequence[str]
    ingredients: Sequence


def allergen_terms(declared: Iterable[str]) -> set[str]:
    terms: set[str] = set()
    for item in declared:
        key = normalise_name(item)
        if not key:
            continue
        terms.add(key)
        terms.update(ALLERGEN_TERMS.get(key, ()))
        # also try singular/plural of the declared word
        if key.endswith("s"):
            terms.add(key[:-1])
        else:
            terms.add(key + "s")
    return terms


def _haystack(recipe: HasIngredients) -> set[str]:
    words: set[str] = set()
    for allergen in recipe.allergens or []:
        words.add(normalise_name(str(allergen)))
    for ingredient in recipe.ingredients or []:
        name = getattr(ingredient, "name", str(ingredient))
        normalised = normalise_name(name)
        words.add(normalised)
        words.update(word for word in normalised.replace(",", " ").split() if word)
    return words


def conflicts(recipe: HasIngredients, declared_allergies: Iterable[str]) -> list[str]:
    """Return the declared allergies this recipe may violate (empty when safe)."""
    terms = allergen_terms(declared_allergies)
    if not terms:
        return []
    haystack = _haystack(recipe)
    hits: list[str] = []
    for allergy in declared_allergies:
        key = normalise_name(allergy)
        if not key:
            continue
        specific = ALLERGEN_TERMS.get(key, (key,))
        if any(term in haystack for term in allergen_terms([key])) or key in haystack:
            hits.append(key)
        elif any(term in haystack for term in specific):
            hits.append(key)
    return sorted(set(hits))


def violates_diet(recipe: HasIngredients, pattern: str) -> bool:
    tags = {normalise_name(str(tag)) for tag in getattr(recipe, "diet_tags", []) or []}
    words = _haystack(recipe)
    if pattern == "vegan":
        return "vegan" not in tags and bool(words & NON_VEGAN)
    if pattern in {"vegetarian", "eggetarian"}:
        allowed = NON_VEGAN - NON_VEGETARIAN
        animal = words & NON_VEGETARIAN
        return bool(animal) or ("vegetarian" not in tags and bool(words & (NON_VEGAN - allowed)))
    if pattern == "pescatarian":
        return bool(words & NON_PESCATARIAN)
    if pattern == "jain":
        return bool(words & (NON_VEGETARIAN | JAIN_FORBIDDEN))
    if pattern in {"halal", "kosher"}:
        return "pork" in words or "bacon" in words or "ham" in words
    return False


def is_safe(recipe: HasIngredients, allergies: Iterable[str], dietary_pattern: str = "omnivore") -> bool:
    return not conflicts(recipe, allergies) and not violates_diet(recipe, dietary_pattern)


def explain_block(
    recipe: HasIngredients, allergies: Iterable[str], dietary_pattern: str = "omnivore"
) -> dict | None:
    allergy_hits = conflicts(recipe, allergies)
    if allergy_hits:
        return {"reason": "allergy", "allergens": allergy_hits}
    if violates_diet(recipe, dietary_pattern):
        return {"reason": "diet", "pattern": dietary_pattern}
    return None


def find_allergen_in_text(allergies: Iterable[str], text: str) -> list[str]:
    """Used to guard free-text suggestions (e.g. a generated recipe or chat proposal)."""
    terms = allergen_terms(allergies)
    lowered = " " + normalise_name(text).replace(",", " ") + " "
    return sorted({term for term in terms if f" {term} " in lowered})
