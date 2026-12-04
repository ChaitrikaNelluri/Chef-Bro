"""The allergy filter is the safety-critical unit: it must be conservative and testable."""

from __future__ import annotations

from dataclasses import dataclass

from app.services.safety import (
    conflicts,
    find_allergen_in_text,
    is_safe,
    violates_diet,
)


@dataclass
class FakeIngredient:
    name: str
    optional: bool = False


@dataclass
class FakeRecipe:
    name: str = "Test dish"
    allergens: tuple = ()
    diet_tags: tuple = ()
    ingredients: tuple = ()


def recipe(*names, allergens=(), tags=()):
    return FakeRecipe(
        allergens=allergens,
        diet_tags=tags,
        ingredients=tuple(FakeIngredient(name) for name in names),
    )


def test_peanut_allergy_matches_declared_and_derived_terms():
    dish = recipe("peanuts", "rice", "soy sauce")
    assert conflicts(dish, ["peanut"]) == ["peanut"]
    assert is_safe(dish, ["peanut"]) is False


def test_allergy_matching_is_case_and_spacing_insensitive():
    dish = recipe("  Crunchy   Peanut  Butter ")
    assert conflicts(dish, [" Peanut "]) == ["peanut"]


def test_dairy_allergy_catches_dairy_products():
    assert conflicts(recipe("paneer", "tomato"), ["milk"]) == ["milk"]
    assert conflicts(recipe("butter", "flour"), ["dairy"]) == ["dairy"]
    assert conflicts(recipe("rice", "tomato"), ["milk"]) == []


def test_egg_allergy_in_recipe_with_egg_ingredient():
    assert conflicts(recipe("egg", "rice"), ["egg"])
    assert not conflicts(recipe("rice", "peas"), ["egg"])


def test_vegan_pattern_excludes_animal_products():
    assert violates_diet(recipe("paneer", "cream"), "vegan") is True
    assert violates_diet(recipe("rice", "tomato", "lentils", tags=("vegan",)), "vegan") is False


def test_vegetarian_pattern_allows_dairy_but_not_meat():
    assert violates_diet(recipe("chicken breast", "rice"), "vegetarian") is True
    assert violates_diet(recipe("paneer", "rice", tags=("vegetarian",)), "vegetarian") is False


def test_pescatarian_allows_fish_not_chicken():
    assert violates_diet(recipe("salmon", "lemon"), "pescatarian") is False
    assert violates_diet(recipe("chicken thigh", "lemon"), "pescatarian") is True


def test_free_text_guard_used_for_generated_recipes():
    hits = find_allergen_in_text(["peanut"], "1 cup rice, 2 tbsp peanut butter, soy sauce")
    assert "peanut" in hits
    assert find_allergen_in_text(["peanut"], "rice, tomato, onion") == []


def test_no_declared_allergy_means_no_conflict():
    assert conflicts(recipe("peanut", "shrimp"), []) == []
    assert is_safe(recipe("peanut", "shrimp"), [])
