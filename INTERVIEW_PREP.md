# Interview Preparation Guide

## Complete Technical Topics for AI Engineering Role

Based on the GenAR PADER Challenge, here are all topics you need to master for the interview.

---

## Table of Contents

1. [AI/LLM Fundamentals](#1-aillm-fundamentals)
2. [Context Engineering](#2-context-engineering)
3. [Prompt Engineering](#3-prompt-engineering)
4. [System Architecture](#4-system-architecture)
5. [Data Engineering](#5-data-engineering)
6. [Python & Programming](#6-python--programming)
7. [Domain Knowledge](#7-domain-knowledge)
8. [Evaluation & Testing](#8-evaluation--testing)
9. [Production & Deployment](#9-production--deployment)
10. [Soft Skills & Behavioral](#10-soft-skills--behavioral)

---

## 1. AI/LLM Fundamentals

### What to Know
- What are Large Language Models (LLMs)?
- How do transformer architectures work? (attention mechanism, tokenization)
- What LLMs are good at vs bad at
- Temperature, top-p, top-k parameters
- Token limits and context windows
- Hallucination - what it is and why it happens
- Deterministic vs stochastic outputs
- API vs self-hosted models
- Cost considerations (tokens, API calls)

### Key Concepts to Explain
```
Q: Why didn't you use the LLM to compute statistics?

A: LLMs are fundamentally probabilistic text generators, not 
   calculators. They predict the next token based on patterns 
   learned during training. For arithmetic:
   - LLMs can make errors (e.g., 247 + 358 = 505)
   - Results are non-deterministic (same input can give different outputs)
   - They cannot guarantee accuracy for mathematical operations
   
   Python/pandas, on the other hand, are deterministic:
   - Same input always produces same output
   - Mathematically precise
   - Fast and reliable
   
   Best practice: Use deterministic computation for data analysis, 
   LLMs for language generation.
```

### Common Interview Questions
1. What is hallucination in LLMs?
2. How does temperature affect LLM output?
3. What is the difference between GPT-3.5, GPT-4, and open-source models?
4. When would you use a smaller model vs larger model?
5. How do you handle token limits?
6. What is RAG (Retrieval-Augmented Generation)?

---

## 2. Context Engineering

### What to Know
- What is context engineering?
- Why context matters more than prompt engineering
- How to design context packets
- Information density vs noise
- Grounding techniques
- Context window management

### Key Concepts to Explain
```
Q: How did you design the context for each PADER section?

A: Each section gets a minimal, focused context packet:
   
   Executive Summary: Only total_cases + serious/non-serious counts
   Demographics: Only age_groups + sex + country distributions
   Reactions: Only common_reactions + serious_reactions
   Outcomes: Only outcome distribution
   Temporal: Only monthly_counts + date range
   
   This is "section-specific context engineering":
   - Right information at the right step
   - Nothing extra that could confuse the model
   - Data pre-computed and structured
   - Clear separation between sections
```

### Design Principles
1. **Minimal Context**: Only what's needed for the specific task
2. **Structured Data**: Pre-processed, not raw
3. **Grounded**: All claims traceable to provided data
4. **Separated**: Each section independent
5. **Testable**: Can verify output against input

---

## 3. Prompt Engineering

### What to Know
- System prompts vs user prompts
- Few-shot vs zero-shot prompting
- Chain-of-thought prompting
- Temperature tuning
- Output format control
- Prompt templates and variable injection
- Adversarial prompt resistance

### Key Concepts to Explain
```
Q: Show me your prompt design for PADER sections.

A: My prompt design follows a structured template:

   [SYSTEM ROLE]
   "You are a pharmaceutical regulatory writer..."

   [CONSTRAINTS]
   "RULES:
    1. ONLY use the data provided...
    2. Write in formal tone...
    3. Be precise with numbers..."

   [DATA PACKET]
   "DATA PROVIDED:
    - Total cases: 30
    - Serious: 10
    - Non-serious: 20"

   [INSTRUCTIONS]
   "Write 2-3 paragraphs summarizing..."

   Key design decisions:
   - Low temperature (0.3) for consistency
   - Explicit constraints to prevent hallucination
   - Data embedded in prompt for grounding
   - Clear output format instructions
```

### Prompt Patterns Used
| Pattern | Usage in Project |
|---------|-----------------|
| Role Prompting | "You are a pharmaceutical regulatory writer" |
| Constraint Prompting | "ONLY use the data provided" |
| Format Control | "Write 2-3 paragraphs" |
| Grounding | Data embedded in prompt |
| Temperature Control | 0.3 for consistency |

---

## 4. System Architecture

### What to Know
- Modular design principles
- Separation of concerns
- Single Responsibility Principle
- Dependency injection
- Configuration management
- Error handling patterns
- Logging and monitoring

### Key Concepts to Explain
```
Q: Why did you separate data processing from LLM generation?

A: This is the "Separation of Concerns" principle:
   
   DataProcessor (Deterministic Layer):
   - Handles data loading, validation, computation
   - Pure Python - no external dependencies
   - Testable, debuggable, predictable
   - Can work without LLM
   
   LLMGenerator (AI Layer):
   - Handles narrative generation only
   - Uses pre-computed data, not raw data
   - Can be swapped (GPT-4, Claude, etc.)
   - Focuses on language quality
   
   Benefits:
   1. Each layer can be tested independently
   2. Data processing is reliable and fast
   3. LLM can be changed without affecting data logic
   4. Costs are predictable (data processing is free)
   5. Debugging is easier (is it data or AI?)
```

### Architecture Patterns
- **Pipeline Pattern**: Sequential processing steps
- **Strategy Pattern**: Swappable LLM backends
- **Builder Pattern**: Report assembly
- **Template Pattern**: Section generation
- **Factory Pattern**: Creating report instances

---

## 5. Data Engineering

### What to Know
- CSV/JSON data handling
- Data validation techniques
- Missing data handling
- Data transformation pipelines
- Feature engineering basics
- Statistical computation
- Data quality metrics

### Key Concepts to Explain
```
Q: How did you handle data quality issues?

A: Multi-layered approach:
   
   1. Validation Layer:
      - Check required columns exist
      - Verify data types
      - Flag missing values
      - Report data quality metrics
   
   2. Transformation Layer:
      - Normalize age groups
      - Standardize country codes
      - Parse dates consistently
   
   3. Computation Layer:
      - Use pandas for aggregations
      - Handle edge cases (empty groups)
      - Compute confidence metrics
   
   4. Reporting Layer:
      - Flag data quality concerns in output
      - Note partial months in temporal analysis
      - Report unknown/missing outcomes
```

### Statistics Computed
| Statistic | Method | Tool |
|-----------|--------|------|
| Serious/Non-serious | Value counts | pandas |
| Age groups | Bin aggregation | pandas.cut |
| Sex distribution | Value counts | pandas |
| Country distribution | Top-N | pandas |
| Common reactions | Frequency | pandas |
| Outcomes | Value counts | pandas |
| Temporal trends | Monthly aggregation | pandas |

---

## 6. Python & Programming

### What to Know
- Python 3.10+ features
- Type hints and annotations
- Dataclasses and Pydantic
- Async/await patterns
- Context managers
- Exception handling
- Virtual environments
- Package management (pip, poetry)

### Code Examples from Project
```python
# Type hints
def compute_statistics(self) -> Dict[str, Any]:
    """Return type is a dictionary with Any values."""

# Dataclasses
@dataclass
class ReportConfig:
    report_type: str
    sections: List[str]
    model: str

# Context manager
with open(file_path) as f:
    data = pd.read_csv(f)

# Exception handling
try:
    response = requests.post(url, json=payload)
    response.raise_for_status()
except requests.exceptions.RequestException as e:
    logger.error(f"API call failed: {e}")
    raise
```

### Key Libraries Used
| Library | Purpose |
|---------|---------|
| pandas | Data processing |
| requests | HTTP calls |
| python-dotenv | Environment variables |
| pathlib | File path handling |
| typing | Type annotations |
| json | Data serialization |
| re | Regular expressions |

---

## 7. Domain Knowledge

### What to Know
- FDA regulatory requirements
- PADER structure and content
- ICSR (Individual Case Safety Reports)
- MedDRA terminology
- Serious vs non-serious adverse events
- Reporting timelines
- Safety signal detection
- Benefit-risk assessment

### Key Concepts to Explain
```
Q: What is a PADER and why is it important?

A: PADER = Periodic Adverse Drug Experience Report
   
   It's a mandatory regulatory document that pharmaceutical 
   companies must submit to the FDA (typically quarterly 
   or annually) summarizing:
   
   1. All adverse events reported for a drug
   2. Serious vs non-serious breakdown
   3. Patient demographics
   4. Most common reactions
   5. Outcomes (recovery, hospitalization, death)
   6. Any emerging safety signals
   
   Importance:
   - Legal requirement (FDA 21 CFR 314.80)
   - Patient safety monitoring
   - Benefit-risk assessment
   - Post-market surveillance
   - Regulatory compliance
```

### Regulatory Terms
| Term | Definition |
|------|-----------|
| PADER | Periodic Adverse Drug Experience Report |
| ICSR | Individual Case Safety Report |
| MedDRA | Medical Dictionary for Regulatory Activities |
| PT | Preferred Term (MedDRA) |
| SOC | System Organ Class |
| SAE | Serious Adverse Event |
| SUSAR | Suspected Unexpected Serious Adverse Reaction |
| DSUR | Development Safety Update Report |
| PSUR | Periodic Safety Update Report |

---

## 8. Evaluation & Testing

### What to Know
- Unit testing with pytest
- Integration testing
- Data validation testing
- LLM output evaluation
- Statistical accuracy verification
- Grounding verification
- Test coverage metrics

### Key Concepts to Explain
```
Q: How did you evaluate the quality of generated reports?

A: Multi-level evaluation approach:
   
   1. Statistical Verification:
      - Check all numbers in report match computed values
      - Verify percentages are correct
      - Ensure no fabricated statistics
   
   2. Grounding Check:
      - Every claim traces to data
      - No hallucinated events
      - No invented case details
   
   3. Format Compliance:
      - All required sections present
      - Proper regulatory tone
      - Correct terminology
   
   4. Human Review:
      - Subject matter expert review
      - Feedback collection
      - Iterative improvement
```

### Testing Strategy
```python
# Unit test example
def test_serious_count():
    processor = DataProcessor("test_data.csv")
    processor.load_data()
    stats = processor.compute_statistics()
    assert stats["serious_vs_non_serious"]["serious"] == 10

# Integration test example
def test_pipeline_end_to_end():
    pipeline = PADERPipeline("test_data.csv")
    report_path = pipeline.run()
    assert Path(report_path).exists()
    assert "PADER" in Path(report_path).read_text()
```

---

## 9. Production & Deployment

### What to Know
- Docker containerization
- CI/CD pipelines
- API design (REST/GraphQL)
- Database design
- Caching strategies
- Monitoring and logging
- Cost optimization
- Security best practices

### Key Concepts to Explain
```
Q: How would you deploy this system to production?

A: Production deployment plan:
   
   1. Containerization:
      - Docker image with Python 3.11
      - Multi-stage build for smaller image
      - Health check endpoints
   
   2. Orchestration:
      - Kubernetes or ECS
      - Auto-scaling based on queue depth
      - Rolling deployments
   
   3. API Layer:
      - FastAPI for async processing
      - Rate limiting
      - Authentication
   
   4. Background Processing:
      - Celery workers for report generation
      - Redis for task queue
      - Retry logic for API failures
   
   5. Storage:
      - PostgreSQL for metadata
      - S3 for report files
      - Redis for caching
   
   6. Monitoring:
      - Prometheus metrics
      - Grafana dashboards
      - Alert on failures
```

### Cost Optimization
| Strategy | Implementation |
|----------|---------------|
| Caching | Cache LLM responses for repeated sections |
| Batching | Process multiple reports in parallel |
| Model Selection | Use smaller models for simpler sections |
| Token Counting | Monitor and limit API usage |
| Local Models | Consider self-hosted for high volume |

---

## 10. Soft Skills & Behavioral

### Common Behavioral Questions

#### Q: Tell me about a time you had to learn a new domain quickly.
**A (STAR Method):**
- **Situation:** I was tasked with building a PADER report generator for pharmaceutical regulatory reporting - a domain I had no prior experience in.
- **Task:** I needed to understand FDA requirements, adverse event terminology, and report structure within days.
- **Action:** I researched regulatory documents, studied sample PADERs, consulted domain experts, and identified the key sections and their requirements.
- **Result:** I built a working prototype that generates compliant PADER reports, demonstrating rapid domain acquisition and practical application.

#### Q: How did you decide what to automate with AI vs deterministic code?
**A:**
I applied a simple framework:
- **Deterministic (Python):** Anything involving numbers, calculations, data transformation, validation - anything that needs to be 100% accurate and reproducible.
- **AI (LLM):** Anything involving language generation, summarization, natural language understanding - where creativity and fluency matter more than precision.
- **Key insight:** Never let AI do math. Let Python do math. Let AI do language.

#### Q: How did you handle the LLM outputting its thinking process?
**A:**
This is a known issue with chain-of-thought models. My approach:
1. Modified prompts to explicitly request "ONLY output final paragraphs"
2. Added post-processing to filter out reasoning artifacts
3. For production, I'd use a model fine-tuned for instruction-following
4. Alternative: Use system prompts that disable chain-of-thought

#### Q: What would you do differently if you had more time?
**A:**
1. Implement automated quality metrics to verify output accuracy
2. Add MedDRA coding for standardized reaction terminology
3. Build a signal detection module for safety analysis
4. Create a human review interface with feedback loops
5. Add multi-format export (PDF, DOCX, electronic submission)

---

## Quick Reference: Key Numbers to Remember

| Metric | Value |
|--------|-------|
| Total test cases | 30 |
| Serious cases | 10 |
| Non-serious cases | 20 |
| Age groups | 5 (0-17, 18-34, 35-54, 55-74, 75+) |
| Countries | 5 (USA, Germany, UK, France, Canada) |
| Common reactions | 7 (Bradycardia, Fatigue, Dizziness, Hypotension, Headache, Cold Extremities, Nausea) |
| Outcomes | 4 (Recovered, Hospitalization, Not Recovered, Unknown) |
| Reporting period | Jan 15 - Apr 5, 2025 |
| LLM temperature | 0.3 |
| Model | Google Gemma 4 31B IT |

---

## Interview Day Tips

1. **Start with the why**: Explain the business problem before diving into technical details
2. **Show your thinking**: Walk through your design decisions step by step
3. **Be honest about tradeoffs**: Every design has pros and cons
4. **Demonstrate learning**: Show how you learned the domain quickly
5. **Connect to production**: Explain how you'd scale this to production
6. **Ask questions**: Show curiosity about their tech stack and challenges

---

## Resources for Further Study

- **FDA Guidance**: 21 CFR 314.80 (Postmarketing Reporting)
- **MedDRA**: https://www.meddra.org/
- **LLM Best Practices**: OpenAI Cookbook, Anthropic Documentation
- **Prompt Engineering**: Google's Prompt Engineering Guide
- **System Design**: "Designing Data-Intensive Applications" by Martin Kleppmann
