# Version 1 Design Document

## PADER System - Extensibility & Production Roadmap

---

## 1. Current State (Version 0)

### What Works
- Deterministic data processing (Python/pandas)
- LLM-based narrative generation (Google Gemma 4 31B IT)
- Section-specific context packets
- Human-in-the-loop review mechanism
- Generates valid PADER report structure

### Limitations
- Single report type (PADER only)
- No automated quality metrics
- No caching for API calls
- No PDF/DOCX export
- No MedDRA coding support
- Limited to CSV input format

---

## 2. Version 1 Architecture

### 2.1 Modular Report Engine

```
┌─────────────────────────────────────────────────────────┐
│                    Report Engine Core                    │
├─────────────────────────────────────────────────────────┤
│                                                         │
│  ┌───────────┐  ┌───────────┐  ┌───────────┐           │
│  │   PADER   │  │   PSUR    │  │   BRSR    │           │
│  │  Module   │  │  Module   │  │  Module   │           │
│  └─────┬─────┘  └─────┬─────┘  └─────┬─────┘           │
│        │              │              │                   │
│        └──────────────┼──────────────┘                   │
│                       │                                  │
│              ┌────────▼────────┐                         │
│              │  Shared Core    │                         │
│              │  - Data Loader  │                         │
│              │  - Validators   │                         │
│              │  - LLM Client   │                         │
│              │  - Templates    │                         │
│              └─────────────────┘                         │
│                                                         │
└─────────────────────────────────────────────────────────┘
```

### 2.2 Configuration-Driven Report Types

```yaml
# report_types.yaml
report_types:
  pader:
    name: "Periodic Adverse Drug Experience Report"
    sections:
      - executive_summary
      - demographics
      - reactions
      - outcomes
      - temporal_analysis
    required_fields:
      - case_id
      - reaction
      - seriousness
      - outcome
      - receipt_date
    optional_fields:
      - age
      - sex
      - country
      - indication

  psur:
    name: "Periodic Safety Update Report"
    sections:
      - executive_summary
      - safety_profile
      - benefit_risk
      - cumulative_data
      - signal_detection
    required_fields:
      - case_id
      - reaction
      - seriousness
      - outcome
      - exposure_data

  dsur:
    name: "Development Safety Update Report"
    sections:
      - study_overview
      - safety_data
      - benefit_risk
    required_fields:
      - case_id
      - reaction
      - study_phase
```

---

## 3. Key Features to Implement

### 3.1 Automated Quality Metrics

```python
class QualityMetrics:
    """Automated quality checks for generated reports."""
    
    def check_data_completeness(self, data: pd.DataFrame) -> float:
        """Percentage of non-null values in critical fields."""
        
    def check_statistical_accuracy(self, computed: dict, report: str) -> list:
        """Verify all statistics in report match computed values."""
        
    def check_grounding(self, report: str, data: dict) -> list:
        """Verify every claim in report traces to data."""
        
    def check_regulatory_format(self, report: str) -> dict:
        """Check adherence to FDA/regulatory formatting."""
        
    def calculate_overall_score(self) -> dict:
        """Combined quality score across all checks."""
```

### 3.2 MedDRA Coding Integration

```python
class MedDRACoder:
    """Map free-text reactions to MedDRA terms."""
    
    def __init__(self, meddra_version: str = "27.0"):
        self.terminology = self._load_meddra(meddra_version)
    
    def code_reaction(self, free_text: str) -> dict:
        """Map reaction text to MedDRA PT code."""
        
    def get_ascending_list(self, pt_codes: list) -> list:
        """Get LLT → PT → HLT → HLGT → SOC hierarchy."""
        
    def validate_coding(self, coded_reactions: list) -> list:
        """Flag low-confidence mappings for review."""
```

### 3.3 Signal Detection

```python
class SignalDetector:
    """Statistical signal detection for safety data."""
    
    def prr_analysis(self, drug_events: dict, background: dict) -> list:
        """Proportional Reporting Ratio analysis."""
        
    def ror_analysis(self, drug_events: dict, background: dict) list:
        """Reporting Odds Ratio analysis."""
        
    def time_to_onset_analysis(self, events: pd.DataFrame) -> dict:
        """Analyze time from drug start to event onset."""
        
    def disproportionality_analysis(self, data: pd.DataFrame) -> dict:
        """Compare reporting rates vs background."""
```

### 3.4 Multi-Format Export

```python
class ReportExporter:
    """Export reports in multiple formats."""
    
    def to_markdown(self, report: str) -> str:
        
    def to_html(self, report: str, template: str = None) -> str:
        
    def to_docx(self, report: str, style: str = "formal") -> bytes:
        
    def to_pdf(self, report: str, template: str = "fda") -> bytes:
        
    def to_electronic_sub(self, report: str) -> dict:
        """Generate FDA Electronic Submissions Gateway format."""
```

### 3.5 Caching & Performance

```python
class ReportCache:
    """Cache LLM responses for repeated sections."""
    
    def __init__(self, cache_dir: str = ".cache"):
        self.cache = shelve.open(f"{cache_dir}/report_cache")
    
    def get_section(self, section_type: str, data_hash: str) -> str:
        
    def set_section(self, section_type: str, data_hash: str, content: str):
        
    def invalidate(self, data_hash: str):
```

---

## 4. Data Pipeline Enhancements

### 4.1 Input Validation

```python
class DataValidator:
    """Validate incoming data against schema."""
    
    SCHEMAS = {
        "icsr": {
            "required": ["case_id", "reaction", "seriousness", "outcome", "receipt_date"],
            "optional": ["age", "sex", "country", "indication", "drug_name", "dose"],
            "types": {
                "case_id": "str",
                "age": "int",
                "receipt_date": "datetime"
            }
        }
    }
    
    def validate(self, df: pd.DataFrame, schema: str = "icsr") -> dict:
        """Return validation results with errors and warnings."""
```

### 4.2 Data Transformation

```python
class DataTransformer:
    """Transform raw data into report-ready format."""
    
    def normalize_reactions(self, df: pd.DataFrame) -> pd.DataFrame:
        """Standardize reaction terms."""
        
    def compute_exposure(self, df: pd.DataFrame) -> dict:
        """Calculate patient-years of exposure."""
        
    def aggregate_by_period(self, df: pd.DataFrame, period: str = "quarterly") -> dict:
        """Aggregate data by reporting period."""
```

---

## 5. Evaluation Framework

### 5.1 Automated Evaluation

```python
class ReportEvaluator:
    """Evaluate generated reports against quality criteria."""
    
    def evaluate_accuracy(self, report: str, data: dict) -> float:
        """Check statistical accuracy."""
        
    def evaluate_completeness(self, report: str, requirements: list) -> float:
        """Check all required sections present."""
        
    def evaluate_grounding(self, report: str, data: dict) -> float:
        """Check all claims traceable to data."""
        
    def evaluate_readability(self, report: str) -> float:
        """Flesch-Kincaid or similar metrics."""
        
    def generate_scorecard(self) -> dict:
        """Comprehensive quality scorecard."""
```

### 5.2 Human Evaluation Interface

```python
class ReviewInterface:
    """Human review interface for generated reports."""
    
    def create_review_session(self, report_id: str) -> str:
        """Create a review session with checklist."""
        
    def submit_feedback(self, session_id: str, feedback: dict):
        """Capture reviewer feedback."""
        
    def get_improvement_suggestions(self, feedback: list) -> list:
        """Use feedback to improve prompts."""
```

---

## 6. Deployment Architecture

### 6.1 API Service

```
┌─────────────────────────────────────────────────────┐
│                   FastAPI Service                    │
├─────────────────────────────────────────────────────┤
│  POST /reports/generate     - Generate new report   │
│  GET  /reports/{id}         - Get report status     │
│  GET  /reports/{id}/download - Download report      │
│  POST /reports/{id}/review  - Submit review         │
│  GET  /health               - Health check          │
└─────────────────────────────────────────────────────┘
                          │
                          ▼
┌─────────────────────────────────────────────────────┐
│              Background Workers (Celery)             │
├─────────────────────────────────────────────────────┤
│  - Data validation                                  │
│  - Statistical computation                          │
│  - LLM generation                                   │
│  - Report assembly                                  │
│  - Quality evaluation                               │
└─────────────────────────────────────────────────────┘
```

### 6.2 Infrastructure

- **Container:** Docker with multi-stage build
- **Orchestration:** Kubernetes or Docker Compose
- **Storage:** PostgreSQL for metadata, S3 for reports
- **Queue:** Redis + Celery for async processing
- **Monitoring:** Prometheus + Grafana

---

## 7. Implementation Priority

### Phase 1 (Weeks 1-2)
- [ ] Configuration-driven report types
- [ ] Input validation
- [ ] MedDRA coding integration
- [ ] Multi-format export (HTML, PDF)

### Phase 2 (Weeks 3-4)
- [ ] Automated quality metrics
- [ ] Signal detection algorithms
- [ ] Caching layer
- [ ] API service

### Phase 3 (Weeks 5-6)
- [ ] Human review interface
- [ ] Feedback loop for prompt improvement
- [ ] PSUR/DSUR report types
- [ ] Electronic submission formatting

### Phase 4 (Weeks 7-8)
- [ ] Deployment infrastructure
- [ ] Monitoring and alerting
- [ ] Documentation
- [ ] Training materials

---

## 8. Technology Stack

| Component | Technology | Rationale |
|-----------|-----------|-----------|
| Language | Python 3.11+ | Data processing ecosystem |
| Data | pandas, numpy | Statistical computation |
| LLM | Google Gemma / GPT-4 | Narrative generation |
| API | FastAPI | Async, high performance |
| Queue | Celery + Redis | Background processing |
| Database | PostgreSQL | ACID compliance |
| Storage | S3 / MinIO | Report storage |
| Export | WeasyPrint, python-docx | PDF/DOCX generation |
| MedDRA | MedDRA terminology files | Regulatory coding |
| Testing | pytest, hypothesis | Quality assurance |
| CI/CD | GitHub Actions | Automated deployment |

---

## 9. Risk Mitigation

| Risk | Impact | Mitigation |
|------|--------|-----------|
| LLM hallucination | High | Deterministic data, grounding verification |
| Data quality issues | High | Pre-validation, quality metrics |
| Regulatory non-compliance | Critical | Format templates, expert review |
| API rate limits | Medium | Caching, retry logic |
| Cost overruns | Medium | Token counting, budget alerts |

---

## 10. Success Metrics

| Metric | Target | Measurement |
|--------|--------|-------------|
| Report accuracy | >95% | Statistical verification |
| Generation time | <5 minutes | End-to-end timing |
| Human review time | <30 minutes | Reviewer feedback |
| Cost per report | <$5 | API usage tracking |
| Regulatory acceptance | 100% | Submission success |
