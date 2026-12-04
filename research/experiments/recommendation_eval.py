"""Offline evaluation of the recommendation ranker.

    DATABASE_URL=... python -m research.experiments.recommendation_eval --k 5

Compares three systems on the hand-labelled query set in
`research/evaluation/datasets/recommendation_queries.json`:

    popularity  - Bayesian-smoothed rating only
    content     - ingredient compatibility only
    hybrid      - the shipped weights (ingredient, nutrition, preference, time, budget, popularity)

Writes `research/reports/recommendation_eval.md` with the measured numbers. Nothing is reported
if the run fails; the file is only replaced on success.
"""

from __future__ import annotations

import argparse
import asyncio
import hashlib
import json
import math
import sys
from datetime import UTC, datetime
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "backend"))

from sqlalchemy import func, select  # noqa: E402

from app.ai.recommendations.engine import (  # noqa: E402
    DEFAULT_WEIGHTS,
    RecommendationContext,
    RecommendationWeights,
    popularity,
    score_recipe,
)
from app.core.db import SessionLocal  # noqa: E402
from app.models.catalog import Recipe  # noqa: E402
from app.repositories import recipes as recipes_repo  # noqa: E402

DATASET = REPO_ROOT / "research" / "evaluation" / "datasets" / "recommendation_queries.json"
REPORT = REPO_ROOT / "research" / "reports" / "recommendation_eval.md"

POPULARITY_WEIGHTS = RecommendationWeights(
    ingredient_compatibility=0.0,
    nutrition_suitability=0.0,
    user_preference=0.0,
    time_suitability=0.0,
    budget_suitability=0.0,
    popularity=1.0,
)
CONTENT_WEIGHTS = RecommendationWeights(
    ingredient_compatibility=1.0,
    nutrition_suitability=0.0,
    user_preference=0.0,
    time_suitability=0.0,
    budget_suitability=0.0,
    popularity=0.0,
)


def precision_at_k(grades: list[int], k: int) -> float:
    top = grades[:k]
    if not top:
        return 0.0
    return sum(1 for grade in top if grade > 0) / len(top)


def recall_at_k(grades: list[int], relevant_total: int, k: int) -> float:
    if relevant_total == 0:
        return 0.0
    return sum(1 for grade in grades[:k] if grade > 0) / relevant_total


def ndcg_at_k(grades: list[int], k: int) -> float:
    gains = [(2**grade) - 1 for grade in grades[:k]]
    dcg = sum(gain / math.log2(index + 2) for index, gain in enumerate(gains))
    ideal = sorted(((2**grade) - 1 for grade in grades), reverse=True)[:k]
    idcg = sum(gain / math.log2(index + 2) for index, gain in enumerate(ideal))
    return dcg / idcg if idcg else 0.0


def hit_rate_at_k(grades: list[int], k: int) -> float:
    return 1.0 if any(grade > 0 for grade in grades[:k]) else 0.0


async def load_recipes(session) -> list[Recipe]:
    rows = (
        (await session.execute(select(Recipe).order_by(Recipe.name))).scalars().unique().all()
    )
    if not rows:
        raise SystemExit(
            "No recipes in the database. Run `python -m app.seed` first, then re-run this script."
        )
    return list(rows)


def order_recipes(recipes, query: dict, weights: RecommendationWeights) -> list[Recipe]:
    context = RecommendationContext(
        available_ingredients={name.lower() for name in query["basket"]},
        preferred_cuisines=[],
        dietary_pattern="omnivore",
        meal_type=query.get("meal_type"),
        max_minutes=query.get("max_minutes"),
        remaining_targets={},
        budget_per_serving=None,
        skill="intermediate",
        weights=weights,
    )
    scored = [score_recipe(recipe, context) for recipe in recipes]
    scored.sort(key=lambda item: (-item.score, item.recipe.name))
    return [item.recipe for item in scored]


async def evaluate(k: int) -> dict:
    dataset = json.loads(DATASET.read_text(encoding="utf-8"))
    dataset_hash = hashlib.sha256(DATASET.read_bytes()).hexdigest()[:12]

    async with SessionLocal() as session:
        recipes = await load_recipes(session)
        total_recipes = int((await session.execute(select(func.count(Recipe.id)))).scalar_one())

    systems = {
        "popularity": POPULARITY_WEIGHTS,
        "content": CONTENT_WEIGHTS,
        "hybrid": DEFAULT_WEIGHTS,
    }
    results: dict[str, dict] = {}
    per_query: list[dict] = []

    for name, weights in systems.items():
        precisions, recalls, ndcgs, hits = [], [], [], []
        for query in dataset["queries"]:
            grades_by_name = query["grades"]
            ordered = order_recipes(recipes, query, weights)
            grades = [grades_by_name.get(recipe.name, 0) for recipe in ordered]
            relevant_total = sum(1 for grade in grades_by_name.values() if grade > 0)
            precisions.append(precision_at_k(grades, k))
            recalls.append(recall_at_k(grades, relevant_total, k))
            ndcgs.append(ndcg_at_k(grades, k))
            hits.append(hit_rate_at_k(grades, k))
            if name == "hybrid":
                per_query.append(
                    {
                        "id": query["id"],
                        "text": query["text"],
                        "top": [
                            {"name": ordered[index].name, "grade": grades[index]}
                            for index in range(min(k, len(ordered)))
                        ],
                        "ndcg": round(ndcg_at_k(grades, k), 3),
                    }
                )
        results[name] = {
            "precision": round(sum(precisions) / len(precisions), 4),
            "recall": round(sum(recalls) / len(recalls), 4),
            "ndcg": round(sum(ndcgs) / len(ndcgs), 4),
            "hit_rate": round(sum(hits) / len(hits), 4),
        }

    return {
        "k": k,
        "dataset": str(DATASET.relative_to(REPO_ROOT)),
        "dataset_hash": dataset_hash,
        "queries": len(dataset["queries"]),
        "catalogue": total_recipes,
        "weights": DEFAULT_WEIGHTS.as_dict(),
        "results": results,
        "per_query": per_query,
        "generated_at": datetime.now(UTC).isoformat(),
    }


def render(report: dict) -> str:
    lines = [
        "# Recommendation evaluation",
        "",
        f"Generated: {report['generated_at']}  ",
        f"Dataset: `{report['dataset']}` (sha256:{report['dataset_hash']})  ",
        f"Queries: {report['queries']} · Catalogue: {report['catalogue']} recipes · K = {report['k']}",
        "",
        "## Systems",
        "",
        "| System | Precision@K | Recall@K | NDCG@K | HitRate@K |",
        "| --- | --- | --- | --- | --- |",
    ]
    for name, metrics in report["results"].items():
        lines.append(
            f"| {name} | {metrics['precision']:.3f} | {metrics['recall']:.3f} | "
            f"{metrics['ndcg']:.3f} | {metrics['hit_rate']:.3f} |"
        )
    lines += [
        "",
        "## Hybrid, per query",
        "",
        "| Query | NDCG@K | Top results (grade) |",
        "| --- | --- | --- |",
    ]
    for query in report["per_query"]:
        top = ", ".join(f"{item['name']} ({item['grade']})" for item in query["top"])
        lines.append(f"| {query['id']}: {query['text']} | {query['ndcg']:.3f} | {top} |")
    lines += [
        "",
        "## How to read this",
        "",
        "- Relevance grades are author-assigned (2 ideal, 1 acceptable). The set is small (10 queries,",
        "  14 recipes), so differences of a few hundredths are noise, not evidence.",
        "- These numbers are a sanity check that the shipped weights behave sensibly and that the",
        "  harness works end to end. They are **not** a claim of superiority over published systems.",
        "- Online acceptance rate is measured separately from `recommendation_events` once real usage",
        "  exists; it is not reported here.",
    ]
    return "\n".join(lines) + "\n"


async def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--k", type=int, default=5)
    args = parser.parse_args()
    report = await evaluate(args.k)
    REPORT.parent.mkdir(parents=True, exist_ok=True)
    REPORT.write_text(render(report), encoding="utf-8")
    print(json.dumps(report["results"], indent=2))
    print(f"report written to {REPORT.relative_to(REPO_ROOT)}")


if __name__ == "__main__":
    asyncio.run(main())
