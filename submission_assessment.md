# GenAR Challenge — Submission Assessment

**Candidate:** Praphul Ragampeta
**Repository:** https://github.com/Pra0530/genar-pader
**Version:** 1.3.0 (VERSION file; CHANGELOG.md documents the full history)
**Submission ZIP:** `output/praphul_ragampeta_genar_challenge.zip` (30 files, 0.06 MB)
**Data:** Bisoprolol ICSR sample (1068 rows, 1024 unique cases, period 2024-12-27 to 2025-12-31)

## What was built

An end-to-end FDA PADER generation system that is **config-driven and LLM-grounded**:

1. **Deterministic statistics layer** (`src/data_processor.py`): totals, uniqueness,
   demographics, reaction/outcome distributions, temporal trends — computed from the
   source data, never from the LLM. Handles missing/malformed values explicitly
   (e.g. `nan` sex -> "not reported", bad age units -> flagged in the data-quality annex).
2. **Section-specific data packets + grounding rules**: the LLM receives only the numbers
   it is allowed to cite, and is explicitly forbidden from introducing others.
3. **Numerical grounding validator** (`src/validator.py`, `--validate`): recomputes every
   figure from the source data and fails the report if any number is untraced or any
   required figure is missing. It caught real defects during development (a hallucinated
   "= 1400" arithmetic line, a dropped figure, comma-mis-split "1,067").
4. **Content cleaner with a regression-tested failure taxonomy**: strips thinking blocks,
   self-corrections, draft/final labels, data-packet echoes, JSON echoes, LLM arithmetic,
   and near-duplicate paragraphs (number-aware dedupe that never merges different figures).
5. **Domain layer** (`src/domain.py`): preliminary label-expectedness review, MedDRA SOC
   roll-up, and ICH E2A expedited reporting obligations (7-day fatal, 15-day serious) —
   all deterministic, all explicitly marked as requiring qualified medical review.
6. **Evaluation harness** (`src/evaluator.py`, `--evaluate`): a transparent **0-100 quality
   score** computed from measured metrics (grounding 30 / coverage 20 / artifacts 20 /
   structure 15 / readability 15), plus an optional advisory LLM-as-judge that honestly
   reports itself as unavailable when it cannot produce parseable scores.
7. **Golden regression harness** (`src/golden.py`): per-section golden fact criteria for the
   reference dataset, run offline in every CI gate.
8. **Zero-code-change generalization proof**: `scripts/make_synthetic.py` + 
   `config/amlodipine.json` produce a validated Amlodipine PSUR (different product, report
   type, and vendor schema) with configuration changes only.
9. **Engineering hygiene**: audit trail with source data hash, prompt version, tokens and
   estimated cost; versioned + stable report outputs; secrets scanner; local CI gate
   (`scripts/run_checks.sh`) and GitHub Actions; 41 regression tests; pinned dependencies.

## Measured results (reproducible)

- Live report (real LLM, v1.3.0): **Quality score 100.0/100** — Validation PASS,
  14/14 required figures covered, 0 artifacts, all 7 sections present and in order,
  readability in range.
- Golden regression: 100% golden fact coverage, PASS.
- Tests: 41/41 green; mock end-to-end + validation PASS; secrets scan PASS;
  ZIP hygiene PASS; clean-clone of the ZIP re-verified (30 files).

## Honest limitations

- Label review is computed from a **curated label subset**; the current authorized
  label must be substituted before regulatory use (one config file change).
- LLM-as-judge is advisory only and may be unavailable (reported, not faked).
- Golden set at N=50 scale and PDF/DOCX export remain roadmap items.
- All LLM-generated content requires qualified medical review before regulatory use.

## How to verify

```
bash scripts/run_checks.sh        # full local CI gate (all steps)
python main.py --data <csv> --validate --evaluate   # live generation + gates
python -m src.golden <csv>        # golden regression
```
