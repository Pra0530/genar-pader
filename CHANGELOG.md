# Changelog

All notable changes to the PADER system. Version numbers in this file are the
source of truth; `VERSION` and the report audit trail (`prompt_version`) mirror
the current release.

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