# Changelog

All notable changes to the PADER system. Version numbers in this file are the
source of truth; `VERSION` and the report audit trail (`prompt_version`) mirror
the current release.

## [1.3.0] - 2026-08-16

### Added
- Transparent 0-100 quality score in the evaluation harness. Every point is a
  measured quantity: grounding (30), figure coverage (20), artifacts (20),
  structure (15), readability (15). 100 is not claimed — it is computed when
  every gate passes, and the rubric ships inside `evaluation_report.md`.
- Golden regression harness (`src/golden.py`, `python -m src.golden`):
  per-section golden fact criteria for the reference dataset, run offline via
  the mock provider. Any regression that drops a required fact, introduces an
  artifact, or fails grounding fails the check (threshold 95).
- Zero-code-change generalization proof: `scripts/make_synthetic.py` generates
  a synthetic Amlodipine dataset with a deliberately different column schema,
  and `config/amlodipine.json` maps it via `schema_map`. New product + new
  report type (PSUR) + new vendor schema = configuration only.
- Mock provider is now fully data-driven: it derives every paragraph from the
  section data packets, so offline tests exercise the same logic paths as live
  generation for any dataset (this caught two `_detect_section` mapping bugs
  where "adverse reactions"/"temporal analysis" produced the wrong mock).
- Local CI gate and GitHub Actions now run the golden regression and the
  generalization proof as mandatory steps.
- Validator hardening: recognizes derived label-review figures
  (reported/unexpected/expected reaction counts) as legitimate, and
  normalizes comma-formatted numbers ("1,067") so they are not mis-split.
- Cleaner hardening (all regression-tested): "Paragraph 2 Content:" /
  "Refining Paragraph 2 for regulatory tone:" label echoes with arbitrary
  words before the colon, and stray double quotes on paragraph lines.
- Sentence floor: every section is guaranteed at least 3 sentences
  (deterministic fallbacks are 2 sentences each), so short sections can no
  longer slip through the structure rubric.

## [1.2.0] - 2026-08-16

### Added
- Domain knowledge layer (`src/domain.py`): preliminary label-expectedness
  review, MedDRA SOC roll-up, ICH E2A expedited reporting obligations.
  All deterministic, driven by `config/label.json` and `config/soc_map.json`.
- Two new report sections (config-driven): "Signal and Label Review" and
  "Expedited Reporting and Compliance". New products/report types still
  require only configuration changes.
- Evaluation harness (`src/evaluator.py`): deterministic metrics (grounding,
  coverage, artifacts, structure, readability) plus an optional, clearly
  labeled LLM-as-judge rubric (`--evaluate` / `--judge`).
- Token usage and estimated API cost captured from the provider and recorded
  in the report audit trail.
- Secrets scanner (`scripts/check_secrets.py`): fails on any API key pattern
  in the source tree or submission ZIP.
- Local CI gate (`scripts/run_checks.sh`): tests, mock E2E, validation gate,
  secrets scan, packaging — mirrors the GitHub Actions workflow.
- Real versioning: `VERSION` + this changelog; `prompt_version` now comes
  from configuration instead of a hardcoded string.
- Git repository initialized with a documented initial commit.

### Changed
- Report now includes computed label-review and expedited-reporting annexes
  so every narrative claim can be cross-checked without trusting the LLM.
- Audit trail extended (tokens, estimated cost, versioned footer).
- `'nan'` sex values normalized to "not reported" (30 cases in sample).

### Fixed
- Removed hardcoded "v1.1" prompt version and versioned footer.
- Content cleaner expanded into a regression-tested failure taxonomy: strips
  thinking blocks, self-correction lines, bare Draft/Final labels,
  `Paragraph 1*:` labels, data-packet echoes (reaction/country/age/monthly/
  JSON blobs), LLM arithmetic ("Total cases = ... = 1400"), and grounding-rule
  echoes — each class covered by a unit test.
- Dedupe is now number-aware: draft/final pairs with identical figures are
  merged (cross-paragraph, threshold 0.5); paragraphs with different figures
  (e.g. 60 vs 59 lists) are never merged.
- `_ensure_complete` now verifies FIGURE COVERAGE, not just paragraph count:
  if the model omits a packet figure, grounded deterministic fallbacks are
  appended (outcomes fallback lists all categories; exec fallback aligned to
  its data packet).
- Validator: derived ICH E2A figures (7/15-day obligations) recognized as
  traceable; age-group boundaries accepted; validator caught a real
  hallucination ("= 1400" arithmetic) and a missing figure during live runs.

## [1.1.0] - 2026-08-16

### Added
- Configuration layer (`src/config.py`, `config/padr.json`): sections, titles,
  product, schema mapping, LLM settings are configuration, not code.
- Numerical grounding validator (`src/validator.py`) with `--validate` hard
  gate: every narrative number must trace to deterministically recomputed
  statistics.
- Data-quality annex and audit trail embedded in every generated report.
- Mock provider for offline/CI runs; structured logging; versioned + stable
  report output files.
- CI workflow (`.github/workflows/ci.yml`), pinned dependencies, 26 tests
  (unit / integration / golden / validator / config / CLI).
- `.env.example`, data-quality report, schema validation.

## [1.0.0] - 2026-08-15

### Added
- Initial end-to-end pipeline: deterministic statistics + LLM narrative
  generation, section-specific data packets, human-in-the-loop review.
- Cleaner that strips LLM drafting/thinking artifacts.
- Submission packaging script.