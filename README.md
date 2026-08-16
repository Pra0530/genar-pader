# PADER Report Generation System

## Overview
AI-powered system for generating FDA PADER (Periodic Adverse Drug Experience Reports) from pharmaceutical adverse event data.

This system demonstrates:
- Deterministic computation for all data analysis (no LLM arithmetic)
- LLM-based narrative generation with grounded data
- Section-specific context packets for reliable output
- Automated numerical grounding validation (hard gate)
- Config-driven report layer (new report types/products = JSON, not code)
- Data-quality annex and audit trail in every generated report
- Human-in-the-loop review mechanism

## Project Structure
```
QuickHyre/
├── src/
│   ├── __init__.py
│   ├── config.py           # ReportConfig / SectionConfig / LLMConfig
│   ├── data_processor.py   # Deterministic data analysis + data-quality report
│   ├── llm_generator.py    # LLM narrative generation (provider abstraction)
│   ├── validator.py        # Automated numerical grounding verification
│   └── pader_pipeline.py   # Main orchestration pipeline (config-driven)
├── config/
│   └── padr.json           # Default PADER report configuration
├── data/                   # Input data directory
├── output/                 # Generated reports (stable + versioned)
├── tests/                  # Unit + integration + golden + validator tests
├── main.py                 # CLI entry point
├── requirements.txt        # Pinned Python dependencies
└── README.md               # This file
```

## Setup

### 1. Install Dependencies
```bash
pip install -r requirements.txt
```

### 2. Configure API Key
Create a `.env` file in the project root (see `.env.example`):
```
GOOGLE_API_KEY=your-google-api-key-here
```
The system uses the Google Gemini API (`gemma-4-31b-it`) for narrative generation.

### 3. Place Data File
Put your CSV data file in the `data/` directory:
```
data/Bisoprolol_icsr_sample_1068rows.csv
```

## Usage

### Basic Usage
```bash
python main.py --data data/Bisoprolol_icsr_sample_1068rows.csv
```

### With Review Mechanism
```bash
python main.py --data data/Bisoprolol_icsr_sample_1068rows.csv --review
```

### With Automated Validation Gate
```bash
python main.py --data data/Bisoprolol_icsr_sample_1068rows.csv --validate
```
Re-computes every figure in the report from the source data; exits with a
non-zero status if any expected figure is missing or any narrative number is
not traceable to the data (hard gate, suitable for CI).

### With Quality Evaluation Harness
```bash
python main.py --data data/Bisoprolol_icsr_sample_1068rows.csv --validate --evaluate
python main.py --data data/Bisoprolol_icsr_sample_1068rows.csv --evaluate --judge
```
Deterministic metrics: grounding pass/fail, figure coverage %, artifact count
(drafting/thinking/echo text), section structure, readability. `--judge` adds
a clearly-labeled LLM-as-judge rubric score; with Gemma the judge frequently
fails to emit parseable scores, in which case it honestly reports itself as
unavailable rather than fabricating a number. Output: `output/evaluation_report.md`.

### Offline / Mock Provider
```bash
python main.py --data data/Bisoprolol_icsr_sample_1068rows.csv --provider mock
```
Runs the full pipeline deterministically without any API key or network —
used for CI and unit tests.

### Custom Config (generalization)
```bash
python main.py --data data/Bisoprolol_icsr_sample_1068rows.csv --config my_config.json
```
Report sections, titles, product name, schema mapping and LLM settings all
come from a JSON config — a new report type or product requires no code change.

### Custom Output Directory
```bash
python main.py --data data/Bisoprolol_icsr_sample_1068rows.csv --output ./my-output
```

## Running Tests
```bash
python -m unittest discover -s tests -v
```

## Architecture

### Components

1. **DataProcessor** (`src/data_processor.py`)
   - Loads and validates CSV/XLSX data
   - Computes all statistics deterministically (no LLM)
   - Provides section-specific data packets
   - Produces a data-quality annex (missing %, unparseable dates, bad age units)

2. **DomainKnowledge** (`src/domain.py`, configs in `config/`)
   - Deterministic pharmacovigilance computations from curated configuration:
     preliminary label-expectedness review (`config/label.json`), MedDRA SOC
     roll-up (`config/soc_map.json`), ICH E2A expedited reporting obligations
   - Every result is marked preliminary and requires medical review

3. **LLMGenerator** (`src/llm_generator.py`)
   - Generates section-specific narratives from config-driven prompts
   - Provider abstraction: `google` (Gemini API) or `mock` (offline)
   - Grounding rule in system prompt: state only facts supported by the numbers
   - Regression-tested content cleaner (failure taxonomy: thinking blocks,
     self-corrections, draft labels, packet echoes, LLM arithmetic, JSON echoes)
   - Figure-coverage enforcement: if the model omits a packet figure,
     deterministic grounded fallbacks are appended
   - Exponential backoff with jitter; token usage captured per run
   - Temperature set low (0.3) for consistency; no data fabrication allowed

4. **ReportValidator** (`src/validator.py`)
   - Recomputes every statistic from the source data
   - Verifies all expected figures (totals, serious/non-serious, top reactions, outcomes) appear
   - Flags any narrative number not traceable to the data (hallucination detection)
   - Runs as a hard gate via `--validate`; caught a real hallucination in testing

5. **ReportEvaluator** (`src/evaluator.py`)
   - Deterministic quality metrics: coverage %, artifact counts, section
     structure/order, min-length, readability
   - Optional LLM-as-judge rubric (`--judge`), honestly labeled as subjective
   - Writes `output/evaluation_report.md`

6. **PADERPipeline** (`src/pader_pipeline.py`)
   - Config-driven orchestration (sections, titles, product from `ReportConfig`)
   - Structured logging, versioned + stable report output
   - Embeds an audit trail (data hash, model, prompt version, tokens, cost, timestamp) in every report
   - Implements human-in-the-loop review

7. **Quality gates** (`scripts/`)
   - `scripts/check_secrets.py`: fails on any API key pattern in source or ZIP
   - `scripts/run_checks.sh`: local CI gate mirroring the GitHub Actions workflow

### Data Flow
```
CSV Input → DataProcessor → Statistics → LLMGenerator → Section Narratives → PADER Report
                                    ↓
                              Data Packets (per section)
```

### Design Principles

1. **Separation of Concerns**: Data computation is separate from narrative generation
2. **Deterministic First**: All numbers come from Python, not LLM
3. **Grounded Generation**: LLM receives only relevant, pre-computed data
4. **Section-Specific**: Each PADER section gets its own context packet
5. **Reviewable**: Human-in-the-loop mechanism for quality assurance

## Evaluation Criteria Met

| Criterion | Implementation |
|-----------|---------------|
| AI Fundamentals | LLM used only for narrative, not data computation |
| Context Engineering | Section-specific data packets + grounding rule in system prompt |
| Prompt Design | Config-driven system prompt, grounded data, low temperature |
| Architecture | Modular, config-driven components; provider abstraction |
| Grounding | Deterministic statistics + automated `ReportValidator` hard gate |
| Evaluation | 33 automated tests (unit/integration/golden/validator/cleaner), evaluation harness, CI workflow |
| Generalization | Config-driven report layer — new product/report type = JSON config |
| Execution | Produces complete PADER report with data-quality annex + audit trail |

## CI / Continuous Verification

A GitHub Actions workflow (`.github/workflows/ci.yml`) runs on every push/PR,
and `scripts/run_checks.sh` replicates it locally:
1. Installs pinned dependencies and runs the offline unit test suite (33 tests).
2. Downloads the sample dataset and runs the full integration + golden tests.
3. Runs the mock end-to-end pipeline and the `--validate` grounding gate.
4. Runs the secrets scanner (`scripts/check_secrets.py`).
5. Repackages the submission ZIP and verifies its hygiene (no `.env`, no data).

## Failure Taxonomy (learned, regression-tested)

Live runs exposed real model failure modes; each is fixed and unit-tested:
- Self-correction lines ("Self-Correction during drafting: ...")
- Bare labels ("Draft:", "Paragraph 2 requirements:", "Paragraph 1*:")
- Data-packet echoes ("Serious reactions: ...", "Countries: EU (356) ...",
  "Monthly counts: ...", JSON blobs, "Input Data: ...")
- LLM arithmetic ("Total cases = 513 + ... = 1400.") — caught by the validator
- Grounding-rule echo and meta-reasoning ("The prompt asks for ...")
- Omitting figures (serious list without the all-cases list) — covered by
  figure-coverage enforcement in `_ensure_complete`
- Near-duplicate draft/final pairs — number-aware dedupe

## Actual Prompt Template

The system assembles a section-specific prompt for each PADER section. Full template used:

```
[SYSTEM]
You are a pharmaceutical regulatory writer generating PADER content.
Output ONLY the final report text. Do NOT include any reasoning,
thinking, role descriptions, task descriptions, rules lists, or drafts.
Write directly in formal regulatory style.

GROUNDING RULE: State only facts directly supported by the numbers provided.
Do not add conclusions, interpretations, or safety judgements (e.g. "no
safety concerns", "benefit-risk unchanged", "no new signals") unless the
provided data explicitly establishes them. If a judgement is required,
describe it as an observation of the data and do not claim certainty beyond
the figures.

[DATA PACKET - example: executive_summary]
Total cases: 30
Serious: 10
Non-serious: 20

[INSTRUCTION]
Write 2 formal paragraphs: starting with overall scope,
then serious/non-serious breakdown.
```

Each section receives only its own data packet:
- `executive_summary` → total + serious/non-serious counts
- `demographics` → age groups, sex, country JSON
- `reactions` → common + serious reaction lists
- `outcomes` → outcome distribution JSON
- `temporal_trends` → date range + monthly counts JSON

## Evaluation at Scale (1,000 reports)

How I would verify correctness when generating 1,000 reports, not one:

1. **Automated statistical verification**: A validator re-computes every number in each generated report from the source CSV and diffs it against the LLM output. Any mismatch (count, percentage, date) fails the report. This is deterministic and runs in milliseconds per report. *(Implemented as `src/validator.py`; run via `--validate`.)*
2. **Grounding check**: Each report's claim set is compared against the data packet that was sent to the LLM — any sentence containing a number not present in the packet is flagged. *(Implemented — untraced-number detection in the validator.)*
3. **Section completeness**: Validate all required PADER sections exist, in order, with minimum length thresholds.
4. **Regression harness**: A golden regression harness (`src/golden.py`) locks per-section golden facts for the reference dataset and runs in every CI gate — any regression that drops a required figure, introduces an artifact, or fails grounding fails the build. *(Implemented; scaling to N=50 expert-reviewed datasets is on the roadmap.)*
5. **Quality score**: A transparent 0-100 rubric computed from measured metrics — grounding (30), figure coverage (20), artifacts (20), structure (15), readability (15). 100 is only reached when every gate passes; the rubric ships inside `evaluation_report.md`. *(Implemented, `--evaluate`.)*
6. **Human sampling**: Randomly sample 5% of generated reports for expert review; track defect rate over time as a quality signal.
7. **Cost/latency budget**: Track tokens per report, cap retries, and alert on cost anomalies. *(Token usage and estimated cost are recorded in the audit trail.)*

### Generalization proof (zero code changes)

`python scripts/make_synthetic.py` generates a synthetic Amlodipine dataset
with a deliberately different column schema; `config/amlodipine.json` maps it
via `schema_map` and switches the report type to PSUR. The pipeline then
produces a validated Amlodipine PSUR with **no code changes**:

```
python main.py --data data/amlodipine_synthetic.csv \
               --config config/amlodipine.json --provider mock --validate --evaluate
```

This runs in every CI gate (local and GitHub).

## Limitations

1. Requires a Google Gemini API key (`GOOGLE_API_KEY` in `.env`) and incurs API costs; the `mock` provider avoids both
2. LLM-generated content should always be reviewed by domain experts
3. Current implementation handles standard CSV/ICSR-format data; custom formats can be mapped via the config `schema_map`
4. The validator checks numerical grounding, not semantic correctness of prose
5. The label/expectedness review is computed from a CURATED label subset — it must be replaced with the current authorized label before regulatory use
6. The LLM-as-judge (`--judge`) is advisory only; with Gemma it often fails to produce parseable scores and honestly reports itself as unavailable
7. The content cleaner is a learned failure taxonomy: new model failure modes are handled by adding a pattern + regression test

## Roadmap

- [x] Config-driven report types (PSUR, PBRER, DSUR = a JSON config)
- [x] Automated numerical grounding validation (`--validate`)
- [x] Data-quality annex and audit trail in reports
- [x] Pinned dependencies + CI workflow
- [x] Golden regression harness (`python -m src.golden`, runs in CI)
- [x] Transparent 0-100 quality score (`--evaluate`)
- [x] Zero-code-change generalization proof (Amlodipine PSUR via config)
- [ ] Golden regression set at scale (N=50 expert-reviewed datasets)
- [ ] PDF/DOCX export
- [ ] MedDRA coding support
- [ ] Trend analysis algorithms
- [ ] Caching for API calls

## License

Internal use only. Data is synthetic and subject to DATA_USAGE_NOTICE.pdf terms.
