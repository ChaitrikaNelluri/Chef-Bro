# Recommendation evaluation

Generated: 2026-12-03T14:16:19.958722+00:00  
Dataset: `research/evaluation/datasets/recommendation_queries.json` (sha256:0d0f0a46ef18)  
Queries: 10 · Catalogue: 14 recipes · K = 5

## Systems

| System | Precision@K | Recall@K | NDCG@K | HitRate@K |
| --- | --- | --- | --- | --- |
| popularity | 0.200 | 0.467 | 0.300 | 0.800 |
| content | 0.380 | 0.883 | 0.938 | 1.000 |
| hybrid | 0.380 | 0.900 | 0.948 | 1.000 |

## Hybrid, per query

| Query | NDCG@K | Top results (grade) |
| --- | --- | --- |
| q1: rice, egg, tomato, onion, garlic; dinner in 30 minutes | 0.726 | Tomato Egg Fried Rice (2), Dal Tadka (0), Paneer Butter Masala (0), Spinach Chickpea Curry (0), Chana Masala (0) |
| q2: chickpeas, tomato, onion, garlic, spinach; lunch | 0.907 | Spinach Chickpea Curry (2), Chana Masala (2), Grilled Chicken Salad with Yogurt Dressing (0), Tomato Egg Fried Rice (0), Cucumber Tomato Salad (0) |
| q3: potato, carrot, zucchini, bell pepper, chickpeas; dinner | 0.945 | Roasted Vegetable Traybake (2), Peanut Sesame Noodles (0), Spinach Chickpea Curry (0), Chana Masala (1), Dal Tadka (0) |
| q4: pasta, mushroom, garlic; quick dinner | 1.000 | Garlic Mushroom Pasta (2), Peanut Sesame Noodles (1), Grilled Chicken Salad with Yogurt Dressing (0), Tomato Egg Fried Rice (0), Dal Tadka (0) |
| q5: banana, oats, egg, milk; breakfast | 0.964 | Banana Oat Pancakes (2), Masala Omelette (0), Vegetable Oats Upma (1), Tomato Egg Fried Rice (0), Cucumber Tomato Salad (0) |
| q6: cucumber, tomato, lemon, onion; snack | 1.000 | Cucumber Tomato Salad (2), Masala Omelette (1), Peanut Sesame Noodles (0), Tomato Egg Fried Rice (0), Vegetable Oats Upma (0) |
| q7: paneer, tomato, cashew, butter; dinner | 1.000 | Paneer Butter Masala (2), Chana Masala (1), Garlic Mushroom Pasta (0), Grilled Chicken Salad with Yogurt Dressing (0), Tomato Egg Fried Rice (0) |
| q8: chicken breast, spinach, cucumber, yogurt; high-protein lunch | 1.000 | Grilled Chicken Salad with Yogurt Dressing (2), Cucumber Tomato Salad (1), Peanut Sesame Noodles (0), Spinach Chickpea Curry (0), Dal Tadka (0) |
| q9: lentils, tomato, garlic, ghee; dinner | 1.000 | Dal Tadka (2), Chana Masala (1), Grilled Chicken Salad with Yogurt Dressing (0), Tomato Egg Fried Rice (0), Paneer Butter Masala (0) |
| q10: rice, lemon, peanut; lunch | 0.933 | Lemon Rice (2), Peanut Sesame Noodles (0), Cucumber Tomato Salad (0), Grilled Chicken Salad with Yogurt Dressing (0), Tomato Egg Fried Rice (1) |

## How to read this

- Relevance grades are author-assigned (2 ideal, 1 acceptable). The set is small (10 queries,
  14 recipes), so differences of a few hundredths are noise, not evidence.
- These numbers are a sanity check that the shipped weights behave sensibly and that the
  harness works end to end. They are **not** a claim of superiority over published systems.
- Online acceptance rate is measured separately from `recommendation_events` once real usage
  exists; it is not reported here.
