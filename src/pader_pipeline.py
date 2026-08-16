"""
PADER Report Generation Pipeline.
Coordinates data processing and LLM generation to produce complete reports.
Config-driven: sections, titles, product name, and LLM settings come from
ReportConfig so new report types/products are configuration, not code.
"""
import hashlib
import logging
from pathlib import Path
from typing import Dict, Any, Optional
from datetime import datetime

from src.config import ReportConfig
from src.data_processor import DataProcessor
from src.domain import (DomainKnowledge, compute_label_review,
                        compute_soc_rollup, compute_expedited_reporting)
from src.llm_generator import LLMGenerator

log = logging.getLogger("pader.pipeline")


class PADERPipeline:
    """Main pipeline for generating PADER regulatory reports."""

    def __init__(self, data_path: str, output_dir: str = "output",
                 config: Optional[ReportConfig] = None):
        self.config = config or ReportConfig.padr()
        self.data_path = Path(data_path)
        self.output_dir = Path(output_dir)
        self.output_dir.mkdir(exist_ok=True)

        self.processor = DataProcessor(data_path, schema_map=self.config.schema_map)
        self.generator = LLMGenerator(self.config)
        self.domain = DomainKnowledge(self.config.label_path, self.config.soc_map_path)

        self.section_contents = {}
        self.metadata = {}
        self.domain_insights = {}

    def run(self) -> str:
        """Execute the full report generation pipeline."""
        log.info("Starting %s generation for %s", self.config.report_type, self.config.product_name)

        # Step 1: Load and validate data
        log.info("Step 1: Loading data...")
        self.processor.load_data()
        validation = self.processor.validate_data()
        log.info("  Loaded %s rows, %s unique cases", validation['total_rows'],
                 validation.get('unique_cases', 'N/A'))
        if validation.get("schema_issues"):
            log.warning("  Schema issues: %s", validation["schema_issues"])

        # Step 2: Compute statistics
        log.info("Step 2: Computing statistics...")
        stats = self.processor.compute_statistics()
        self.domain_insights = self._compute_domain_insights(stats)

        # Step 3: Generate each section
        log.info("Step 3: Generating report sections...")
        for section in self.config.section_keys():
            log.info("  Generating %s...", section)
            data = self.processor.get_section_data(section)
            if section == "label_review":
                data["label_review"] = self.domain_insights["label_review"]
            if section == "compliance":
                data["expedited"] = self.domain_insights["expedited"]
            narrative = self.generator.generate_section(section, data)
            self.section_contents[section] = narrative

        # Step 4: Assemble and audit
        log.info("Step 4: Assembling report...")
        self.metadata = self._build_metadata(validation)
        report = self._assemble_report(stats)

        # Step 5: Save (stable + timestamped/versioned)
        stable_path = self.output_dir / f"{self.config.report_type}_{self.config.product_name}_Report.md"
        stable_path.write_text(report, encoding="utf-8")
        versioned = self.output_dir / f"{self.config.report_type}_{self.config.product_name}_Report_{self.metadata['generated_ts']}.md"
        versioned.write_text(report, encoding="utf-8")
        log.info("  Report saved to: %s (versioned: %s)", stable_path, versioned)

        log.info("%s generation complete!", self.config.report_type)
        return str(stable_path)

    def _compute_domain_insights(self, stats: Dict[str, Any]) -> Dict[str, Any]:
        """Deterministic domain computations feeding the LLM and the appendix."""
        serious = int(stats["serious_vs_non_serious"].get("serious", 0))
        non_serious = int(stats["serious_vs_non_serious"].get("non-serious", 0))
        fatal = int(stats.get("fatal_cases", 0))
        return {
            "label_review": compute_label_review(stats["common_reactions"], self.domain),
            "soc_rollup": compute_soc_rollup(stats["common_reactions"], self.domain),
            "expedited": compute_expedited_reporting(serious, non_serious, fatal),
        }

    def _build_metadata(self, validation: Dict[str, Any]) -> Dict[str, Any]:
        df_hash = ""
        if self.processor.df is not None:
            df_hash = hashlib.sha256(
                self.processor.df.to_csv(index=False).encode()
            ).hexdigest()[:12]
        tokens = self.generator.usage_summary()
        return {
            "report_type": self.config.report_type,
            "product": self.config.product_name,
            "provider": self.config.llm.provider,
            "model": self.config.llm.model,
            "rows": validation.get("total_rows"),
            "unique_cases": validation.get("unique_cases"),
            "data_hash": df_hash,
            "prompt_version": self.config.llm.prompt_version,
            "total_tokens": tokens.get("total_tokens", 0),
            "prompt_tokens": tokens.get("prompt_tokens", 0),
            "completion_tokens": tokens.get("completion_tokens", 0),
            "estimated_cost_usd": round(tokens.get("total_tokens", 0) * 0.0000001, 6),
            "generated_ts": datetime.now().strftime("%Y%m%d_%H%M%S"),
            "generated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        }

    def _assemble_report(self, stats: Dict[str, Any]) -> str:
        m = self.metadata
        header = f"""# {self.config.report_title}

## Product: {self.config.product_name}
**Report Period:** {stats.get('temporal_trends', {}).get('earliest', 'N/A')} to {stats.get('temporal_trends', {}).get('latest', 'N/A')}
**Total Cases:** {stats.get('total_cases', 'N/A')}
**Generated:** {m['generated_at']}

---

"""

        sections_text = ""
        for section in self.config.section_keys():
            title = self.config.section_title(section)
            content = self.section_contents.get(section, "Section not generated.")
            sections_text += f"## {title}\n\n{content}\n\n---\n\n"

        dq = self.processor.data_quality_report()
        dq_lines = "\n".join(f"- {k}: {v}" for k, v in dq.items())

        lr = self.domain_insights.get("label_review", {})
        lr_lines = []
        for group in ("expected", "unexpected", "not_an_adr"):
            for item in lr.get("groups", {}).get(group, []):
                lr_lines.append(
                    f"- {item['reaction']} ({item['count']}): {group.replace('_', ' ')} "
                    f"- {item.get('labeled_frequency', 'N/A')}"
                )
        lr_summary = "; ".join(
            f"{k}: {v}" for k, v in lr.get("totals", {}).items()
        )

        soc_lines = "\n".join(
            f"- {r['soc']}: {r['count']}"
            for r in self.domain_insights.get("soc_rollup", [])
        )

        exp = self.domain_insights.get("expedited", {})
        exp_lines = "\n".join(f"- {k}: {v}" for k, v in exp.items())

        footer = f"""## Appendix: Data Quality Notes

This report was generated using AI-assisted analysis of adverse event data. All statistics are computed deterministically from the source data. Narrative sections are generated by language model and should be reviewed by qualified personnel before regulatory submission.

### Data Quality Summary
{dq_lines}

### Computed Label Review (preliminary)
{lr_summary}
{chr(10).join(lr_lines)}

### Computed MedDRA SOC Roll-up
{soc_lines}

### Computed Expedited Reporting Obligations (ICH E2A)
{exp_lines}

### Audit Trail
- Report type: {m['report_type']}
- Product: {m['product']}
- LLM provider/model: {m['provider']} / {m['model']}
- Prompt version: {m['prompt_version']}
- Token usage: {m['total_tokens']} total ({m['prompt_tokens']} prompt / {m['completion_tokens']} completion)
- Estimated API cost (placeholder rate): ${m['estimated_cost_usd']}
- Source rows / unique cases: {m['rows']} / {m['unique_cases']}
- Source data hash (sha256, 12): {m['data_hash']}
- Generated at: {m['generated_at']}

---
*Report generated by {self.config.report_type} Automation System v{m['prompt_version']}*
"""
        return header + sections_text + footer

    def generate_with_review(self) -> Dict[str, str]:
        """Generate report with human-in-the-loop review mechanism."""
        report_path = self.run()

        review_path = self.output_dir / "REVIEW_INSTRUCTIONS.md"
        review_content = """# Report Review Instructions

Please review the generated report and provide feedback.

## Review Checklist
- [ ] All statistics are accurate
- [ ] Narrative sections are factually consistent with data
- [ ] Tone is appropriate for regulatory submission
- [ ] No fabricated information
- [ ] Data quality concerns are properly flagged
- [ ] Every number in the narrative traces to the data quality summary

## Sections to Review
"""
        for section in self.config.section_keys():
            review_content += f"- [ ] {self.config.section_title(section)}\n"

        review_content += """
## Feedback
Please add your comments below:
"""
        review_path.write_text(review_content, encoding="utf-8")

        return {
            "report_path": report_path,
            "review_path": str(review_path),
            "metadata": self.metadata,
        }
