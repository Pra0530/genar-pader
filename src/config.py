"""
Configuration layer for the PADER report generation system.

Makes the product, report sections, LLM provider/model, and data schema
configurable instead of hardcoded. A new drug, a new report type, or a new
vendor schema can be supported by changing configuration/data rather than code.
"""
import json
from dataclasses import dataclass, field, asdict
from pathlib import Path
from typing import Dict, List, Any, Optional


@dataclass
class SectionConfig:
    """A single report section: key, title, and generation guidance."""
    key: str
    title: str
    paragraphs: int = 2


@dataclass
class LLMConfig:
    """LLM provider/model settings."""
    provider: str = "google"          # google | mock (mock = deterministic, offline tests)
    model: str = "gemma-4-31b-it"
    temperature: float = 0.3
    max_output_tokens: int = 4096
    max_retries: int = 3
    timeout: int = 60
    prompt_version: str = "1.2.0"


@dataclass
class ReportConfig:
    """Top-level report configuration."""
    product_name: str = "Bisoprolol"
    report_type: str = "PADER"
    report_title: str = "Periodic Adverse Drug Experience Report (PADER)"
    data_path: str = "data/Bisoprolol_icsr_sample_1068rows.csv"
    label_path: str = "config/label.json"
    soc_map_path: str = "config/soc_map.json"
    sections: List[SectionConfig] = field(default_factory=list)
    llm: LLMConfig = field(default_factory=LLMConfig)
    schema_map: Dict[str, str] = field(default_factory=dict)
    # Optional per-section paragraph guidance (what each paragraph must cover).
    paragraph_guidance: Dict[str, str] = field(default_factory=dict)
    # Anti-conclusion guard: forbids statements not derivable from the packet.
    grounding_rule: str = (
        "GROUNDING RULE: State ONLY facts directly supported by the numbers "
        "provided above. Do NOT add conclusions, interpretations, or safety "
        "judgements (e.g. 'no safety concerns', 'benefit-risk unchanged', "
        "'no new signals') unless the provided data explicitly establishes them. "
        "If a judgement is required, describe it as an observation of the data "
        "and do not claim certainty beyond the figures."
    )

    @classmethod
    def padr(cls) -> "ReportConfig":
        """Default PADER configuration."""
        return cls(
            sections=[
                SectionConfig("executive_summary", "Executive Summary"),
                SectionConfig("demographics", "Patient Demographics"),
                SectionConfig("reactions", "Adverse Reactions"),
                SectionConfig("outcomes", "Outcomes"),
                SectionConfig("temporal_trends", "Temporal Analysis"),
                SectionConfig("label_review", "Signal and Label Review"),
                SectionConfig("compliance", "Expedited Reporting and Compliance"),
            ],
            schema_map={
                "safetyreportid": "case_id",
                "patient_patientonsetage": "age",
                "patient_patientsex": "sex",
                "primarysourcecountry": "country",
                "patient_reaction_reactionmeddrapt": "reaction",
                "patient_reaction_reactionoutcome": "outcome",
                "receiptdate": "receipt_date",
            },
            paragraph_guidance={
                "executive_summary": (
                    "Paragraph 1: reporting period scope and total number of cases received. "
                    "Paragraph 2: serious vs non-serious breakdown using the provided counts."
                ),
                "demographics": (
                    "Paragraph 1: total reports, unique patients, age group distribution, and sex "
                    "distribution (including any 'not reported' values). "
                    "Paragraph 2: geographic distribution of reports by country."
                ),
                "reactions": (
                    "Paragraph 1: most commonly reported adverse reactions with their counts. "
                    "Paragraph 2: most commonly reported SERIOUS adverse reactions with their counts."
                ),
                "outcomes": (
                    "Paragraph 1: outcome distribution for the majority of cases. "
                    "Paragraph 2: outcomes requiring attention (fatal, not recovered, with sequelae, unknown)."
                ),
                "temporal_trends": (
                    "Paragraph 1: reporting period and month-by-month report counts. "
                    "Paragraph 2: whether monthly volume is stable or shows a notable peak/trough, "
                    "stated as an observation of the counts, not a safety conclusion."
                ),
                "label_review": (
                    "Paragraph 1: report the computed preliminary expectedness split - how many of "
                    "the reported reactions are consistent with the curated product label versus "
                    "potentially unexpected (e.g. acute kidney injury), naming the top unexpected "
                    "reaction and its count. State clearly this is a preliminary computational "
                    "screening requiring medical review. "
                    "Paragraph 2: report the MedDRA System Organ Class roll-up of the top reactions "
                    "with counts."
                ),
                "compliance": (
                    "Paragraph 1: report the computed expedited reporting obligations per ICH E2A - "
                    "fatal serious cases (7 calendar days) and other serious cases (15 calendar "
                    "days) - as obligations derived from the reported data. "
                    "Paragraph 2: note that these are computed from reported seriousness/outcome "
                    "flags, that life-threatening criteria are not available in the dataset, and "
                    "that case-level medical review determines actual reporting obligations."
                ),
            },
        )

    def section_keys(self) -> List[str]:
        return [s.key for s in self.sections]

    def section_title(self, key: str) -> str:
        for s in self.sections:
            if s.key == key:
                return s.title
        return key.replace("_", " ").title()

    @classmethod
    def from_file(cls, path: str) -> "ReportConfig":
        """Load configuration from a JSON file (overrides defaults)."""
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        base = cls.padr()
        if "product_name" in raw:
            base.product_name = raw["product_name"]
        if "report_type" in raw:
            base.report_type = raw["report_type"]
        if "report_title" in raw:
            base.report_title = raw["report_title"]
        if "data_path" in raw:
            base.data_path = raw["data_path"]
        if "label_path" in raw:
            base.label_path = raw["label_path"]
        if "soc_map_path" in raw:
            base.soc_map_path = raw["soc_map_path"]
        if "schema_map" in raw:
            base.schema_map = raw["schema_map"]
        if "paragraph_guidance" in raw:
            base.paragraph_guidance.update(raw["paragraph_guidance"])
        if "llm" in raw:
            base.llm = LLMConfig(**{**asdict(base.llm), **raw["llm"]})
        if "sections" in raw:
            base.sections = [SectionConfig(**s) for s in raw["sections"]]
        return base

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)
