# Research and evaluation

Three sub-studies share one harness directory (`research/`). **No result is claimed before it is
measured**, and anything that has not been run is marked `NOT_MEASURED` here rather than estimated.

Current implementation state:

| Study | Harness code | Status |
| --- | --- | --- |
| A. Hybrid recommendation | `research/experiments/recommendation_eval.py` | **Implemented and run**; numbers below are from a real run |
| B. RAG-grounded assistant | not written yet | Protocol defined; `NOT_MEASURED` |
| C. Multimodal recognition | not written yet | Protocol defined; `NOT_MEASURED` |

## A. Hybrid recipe recommendation

**Question.** Does the shipped weighted hybrid rank the "what can I cook now?" query better than a
popularity baseline or a pure content baseline?

**Dataset.** `research/evaluation/datasets/recommendation_queries.json` — 10 hand-written queries
(ingredient basket + meal type + time limit) over the 14 seed recipes, with graded relevance labels
(2 = ideal, 1 = acceptable, absent = unsuitable). Single annotator (the author).

**Systems.**
1. `popularity` — Bayesian-smoothed mean rating only.
2. `content` — ingredient compatibility only.
3. `hybrid` — shipped weights (0.30 ingredient, 0.20 nutrition, 0.20 preference, 0.15 time, 0.10
   budget, 0.05 popularity).

**Metrics.** Precision@5, Recall@5, NDCG@5 (gain `2^rel − 1`), HitRate@5.

**Measured results** (K = 5, run 2026-12-03, seed catalogue):

| System | Precision@5 | Recall@5 | NDCG@5 | HitRate@5 |
| --- | --- | --- | --- | --- |
| popularity | 0.200 | 0.467 | 0.301 | 0.800 |
| content | 0.380 | 0.883 | 0.938 | 1.000 |
| hybrid | 0.380 | 0.900 | 0.948 | 1.000 |

Reproduce (the report is regenerated, never hand-edited):

```bash
DATABASE_URL=sqlite+aiosqlite:///./backend/var/chefbro.db \
PYTHONPATH=.:backend backend/.venv/bin/python -m research.experiments.recommendation_eval --k 5
# → research/reports/recommendation_eval.md
```

**Interpretation, honestly.** On this dataset the ingredient score does almost all the work; the
hybrid's advantage over pure content is small (+0.017 recall, +0.010 NDCG) and within noise for 10
queries. The defensible claim is *"the shipped ranker is clearly better than popularity and at least
as good as content-only"* — not *"the hybrid beats the state of the art"*.

**Confounds / limits.**
- The labels were written by the same person who chose the weights, so the ranker is being graded on
  agreement with its own policy. A second annotator and inter-rater agreement are needed.
- 14 recipes, 10 queries: differences of a few hundredths are noise.
- The `content` baseline here is ingredient-only; a stronger baseline would add TF-IDF over
  instructions.
- No collaborative filtering (no user population), so no online acceptance rate is reported. The
  product records `recommendation_events`, which is the instrumentation for that metric later.

## B. RAG-grounded cooking assistant — NOT_MEASURED

**Question.** Does retrieval grounding reduce food-safety errors and improve instruction
completeness versus an ungrounded model?

**Protocol (defined, harness not written).**
- 40 cooking questions (technique, substitution, storage, safety, regional) each with a reference
  answer and a list of required points.
- Conditions: `plain` (no retrieval, no tools), `rag` (retrieved passages + citations),
  `rag+tools` (shipped configuration).
- Metrics: retrieval precision@4; answer correctness (0–2 rubric); groundedness (share of factual
  claims supported by a cited chunk); citation accuracy (cited ids ⊆ retrieved ids — enforced in
  code, so it is measurable end to end); instruction completeness; **food-safety error rate**
  (unsafe storage time/temperature, undercooked poultry, cross-contamination).
- Judging: a fixed rubric with a second model pass, plus the raw (question, retrieved chunks,
  answer) triples written to the report so any score can be audited by hand.

Why it is not measured yet: it needs paid model calls (OpenAI/Gemini key) that this environment does
not have. The retrieval half can be exercised today — `backend/app/ai/rag/` ingests 6 documents into
49 chunks and the retriever runs on the deterministic local embedder used by the test suite — but
retrieval alone is not an answer-quality result.

## C. Multimodal ingredient recognition — NOT_MEASURED

**Protocol (defined, harness not written).**
- ~50 photographs of ingredient arrangements with ground-truth ingredient lists and a hidden-
  ingredient field (oil, salt, spices) that no image can reveal.
- Conditions: `image-only` and `image+confirmation` (the user corrects the candidate list).
- Metrics: precision/recall/F1 per ingredient; user correction rate (edits ÷ candidates);
  downstream safety: how often a suggestion implies an allergen that was never visible.

**Documented failure mode.** Vision cannot recover quantities, hidden ingredients, spices or
allergens. The product therefore returns *candidates with confidence* and requires explicit
confirmation (`POST /food-recognition/{id}/confirm`); confirmed items are added with quantity 1 and
the UI tells the user to adjust. This is a product constraint derived from the failure mode, not an
unfinished feature.

## Reproducibility

- The recommendation dataset is versioned in `research/evaluation/datasets/`; each report records
  dataset hash, K, weights and the timestamp of the run.
- `research/reports/*.md` are generated by the harness. Do not hand-edit them.
- Nothing in this document is a measured claim unless a report under `research/reports/` backs it.
