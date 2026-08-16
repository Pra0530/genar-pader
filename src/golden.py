"""
Golden regression harness.

Runs the full pipeline (mock provider, offline) against golden per-section
fact criteria and scores the result. Any regression that drops a required
fact, introduces an artifact, or fails the grounding gate fails the check.

This is the "evaluation at scale" baseline: every release must not degrade
output against the golden criteria before it can be shipped.
"""
import re
import sys
from pathlib import Path
from typing import Dict, Any, List, Tuple

from src.config import ReportConfig
from src.pader_pipeline import PADERPipeline
from src.evaluator import ReportEvaluator
from src.validator import ReportValidator

# Golden criteria: facts that MUST appear in each section of a PADER report
# for the reference Bisoprolol dataset. Tied to the deterministic stats.
GOLDEN_CRITERIA: Dict[str, List[str]] = {
    "executive_summary": ["1068", "1067", "1"],
    "demographics": ["1024", "520", "518", "30", "0-17", "75+"],
    "reactions": ["acute kidney injury", "81", "60", "59", "48"],
    "outcomes": ["513", "357", "235", "205", "69", "21"],
    "temporal_trends": ["108", "20", "2024", "2025"],
    "label_review": ["acute kidney injury", "unexpected", "preliminary", "medical review"],
    "compliance": ["7", "15", "69", "998"],
}


def section_bodies(report_text: str, config: ReportConfig) -> Dict[str, str]:
    """Extract each section's narrative body (between headings)."""
    titles = {k: config.section_title(k) for k in config.section_keys()}
    bodies = {}
    lines = report_text.split("\n")
    current = None
    buffer = []
    for line in lines:
        if line.startswith("## "):
            if current and buffer:
                bodies[current] = "\n".join(buffer)
            current = None
            buffer = []
            for k, t in titles.items():
                if line.strip() == f"## {t}":
                    current = k
            if line.strip().startswith("## Appendix"):
                break
        elif current is not None:
            buffer.append(line)
    if current and buffer:
        bodies[current] = "\n".join(buffer)
    return bodies


def run_golden(data_path: str, config: ReportConfig, output_dir: str = "output",
               score_threshold: int = 95) -> Dict[str, Any]:
    """Generate (mock) and score against golden criteria."""
    pipeline = PADERPipeline(data_path, output_dir=output_dir, config=config)
    report_path = pipeline.run()
    report_text = Path(report_path).read_text(encoding="utf-8")

    validator = ReportValidator(data_path, schema_map=config.schema_map)
    evaluator = ReportEvaluator(validator, config)
    metrics = evaluator.evaluate(report_text)

    bodies = section_bodies(report_text, config)
    failures = []
    covered_total = 0
    required_total = 0
    for section, facts in GOLDEN_CRITERIA.items():
        body = bodies.get(section, "")
        for fact in facts:
            required_total += 1
            if re.search(re.escape(fact), body, flags=re.IGNORECASE):
                covered_total += 1
            else:
                failures.append((section, fact))

    golden_score = round(100 * covered_total / max(required_total, 1), 1)
    result = {
        "golden_coverage": golden_score,
        "golden_failures": failures,
        "quality_score": metrics["quality_score"]["total"],
        "overall_pass": metrics["overall_pass"],
        "passed": (golden_score >= score_threshold
                   and metrics["quality_score"]["total"] >= score_threshold
                   and metrics["overall_pass"]),
        "score_threshold": score_threshold,
    }
    return result


if __name__ == "__main__":
    data = sys.argv[1] if len(sys.argv) > 1 else "data/Bisoprolol_icsr_sample_1068rows.csv"
    cfg = ReportConfig.padr()
    cfg.llm.provider = "mock"
    result = run_golden(data, cfg)
    print(f"Golden coverage: {result['golden_coverage']}% "
          f"(failures: {result['golden_failures'] or 'none'})")
    print(f"Quality score:   {result['quality_score']}/100")
    print(f"Overall pass:    {result['overall_pass']}")
    print("GOLDEN CHECK: PASS" if result["passed"] else "GOLDEN CHECK: FAIL")
    sys.exit(0 if result["passed"] else 1)