# PADER System Architecture

## System Overview

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                           PADER Generation System                          │
└─────────────────────────────────────────────────────────────────────────────┘

┌──────────────────┐      ┌──────────────────┐      ┌──────────────────┐
│                  │      │                  │      │                  │
│   CSV Input      │ ───> │  DataProcessor   │ ───> │  LLMGenerator    │
│   (1068 rows)    │      │  (Deterministic) │      │  (Narrative)     │
│                  │      │                  │      │                  │
└──────────────────┘      └──────────────────┘      └──────────────────┘
                                   │                          │
                                   │                          │
                                   ▼                          ▼
                          ┌──────────────────┐      ┌──────────────────┐
                          │                  │      │                  │
                          │   Statistics     │      │  Section Content │
                          │   & Data Packets │      │  (Per Section)   │
                          │                  │      │                  │
                          └──────────────────┘      └──────────────────┘
                                   │                          │
                                   │                          │
                                   └──────────┬───────────────┘
                                              │
                                              ▼
                                   ┌──────────────────┐
                                   │                  │
                                   │ PADERPipeline    │
                                   │ (Orchestration)  │
                                   │                  │
                                   └──────────────────┘
                                              │
                                              ▼
                                   ┌──────────────────┐
                                   │                  │
                                   │  Final PADER     │
                                   │  Report (.md)    │
                                   │                  │
                                   └──────────────────┘
                                              │
                                              ▼
                                   ┌──────────────────┐
                                   │                  │
                                   │ Human Review     │
                                   │ (Optional)       │
                                   │                  │
                                   └──────────────────┘
```

## Data Flow Details

### 1. Input Stage
```
CSV File (Bisoprolol_icsr_sample_1068rows.csv)
    │
    └──> DataProcessor.load_data()
         └──> Raw DataFrame
```

### 2. Processing Stage (Deterministic)
```
DataFrame
    │
    ├──> validate_data()        → Data quality metrics
    │
    └──> compute_statistics()
         ├──> _compute_seriousness()
         ├──> _compute_age_groups()
         ├──> _compute_sex_distribution()
         ├──> _compute_country_distribution()
         ├──> _compute_common_reactions()
         ├──> _compute_serious_reactions()
         ├──> _compute_outcomes()
         └──> _compute_temporal_trends()
              │
              └──> Statistics Dict (No LLM involved)
```

### 3. Section-Specific Data Packets
```
Statistics Dict
    │
    └──> get_section_data(section)
         ├──> "executive_summary" → {total_cases, serious_vs_non_serious}
         ├──> "demographics" → {age_groups, sex, countries}
         ├──> "reactions" → {common_reactions, serious_reactions}
         ├──> "outcomes" → {outcome_distribution}
         └──> "temporal_trends" → {monthly_counts, date_range}
```

### 4. LLM Generation Stage
```
Data Packet (per section)
    │
    └──> LLMGenerator.generate_section()
         │
         ├──> System Prompt (Rules & Constraints)
         │    └──> "Only use provided data, no fabrication"
         │
         ├──> Section Prompt (Template)
         │    └──> "Generate Executive Summary with these stats..."
         │
         └──> OpenAI API Call (gpt-4, temp=0.3)
              │
              └──> Section Narrative (Grounded in data)
```

### 5. Assembly Stage
```
Section Narratives
    │
    └──> PADERPipeline._assemble_report()
         │
         ├──> Header (Title, Period, Total Cases)
         ├──> Executive Summary
         ├──> Demographics
         ├──> Adverse Reactions
         ├──> Outcomes
         ├──> Temporal Analysis
         └──> Footer (Data Quality Notes)
              │
              └──> Final PADER Report (.md)
```

## Key Design Decisions

### 1. Deterministic vs LLM
- **Deterministic**: All numerical computations, statistics, aggregations
- **LLM**: Narrative generation, text summarization, report writing
- **Reason**: LLMs are unreliable for arithmetic; Python is deterministic

### 2. Section-Specific Context
- **Problem**: Dumping all data confuses the LLM
- **Solution**: Each PADER section gets only relevant data packet
- **Benefit**: More focused, accurate output

### 3. Grounding Mechanism
- **Implementation**: Data passed in prompt, not retrieved from memory
- **Benefit**: No hallucination of statistics, traceable claims
- **Verification**: Every number in report can be traced to data

### 4. Human-in-the-Loop
- **Implementation**: Review checklist and feedback mechanism
- **Purpose**: Quality assurance before regulatory submission
- **Output**: REVIEW_INSTRUCTIONS.md with checklist

## Extensibility

### Adding New Report Types
1. Create new section mapping in `pader_pipeline.py`
2. Add section-specific prompts in `llm_generator.py`
3. Implement any new statistics in `data_processor.py`

### Adding New Data Sources
1. Extend `DataProcessor` to handle new CSV formats
2. Add new column mappings in statistics methods
3. Update validation rules

### Adding New LLM Providers
1. Create new generator class (e.g., `AnthropicGenerator`)
2. Implement same interface as `LLMGenerator`
3. Update pipeline to accept generator parameter
