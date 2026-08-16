"""
ReportValidator: automated grounding verification for generated reports.

Every number that appears in a report's narrative must trace back to the
deterministically computed statistics. This validator:
  1. Recomputes all statistics from the source data (deterministic).
  2. Checks that each expected key figure appears in the report text.
  3. Flags any number in the narrative that is NOT derivable from the stats
     or the report header (catches hallucinated totals/counts).
"""
import re
from typing import Dict, Any, List, Tuple
from pathlib import Path

from src.data_processor import DataProcessor


class ReportValidator:
    """Verifies that a generated report is numerically grounded in the source data."""

    def __init__(self, data_path: str, schema_map: Dict[str, str] | None = None):
        self.processor = DataProcessor(data_path, schema_map=schema_map)
        self.processor.load_data()
        self.stats = self.processor.compute_statistics()
        self.allowed_numbers = self._build_allowed_number_set()

    def _build_allowed_number_set(self) -> set:
        """All integers that legitimately appear in the report (counts + period years)."""
        allowed = set()
        s = self.stats

        allowed.add(s.get("total_cases", 0))
        allowed.add(s.get("unique_cases", 0))
        allowed.update(int(v) for v in s.get("serious_vs_non_serious", {}).values())
        allowed.update(int(v) for v in s.get("age_groups", {}).values())
        for key in s.get("age_groups", {}):
            for part in re.findall(r"\d+", str(key)):
                allowed.add(int(part))
        allowed.update(int(v) for v in s.get("sex_distribution", {}).values())
        allowed.update(int(v) for v in s.get("country_distribution", {}).values())
        allowed.update(int(r["count"]) for r in s.get("common_reactions", []))
        allowed.update(int(r["count"]) for r in s.get("serious_reactions", []))
        allowed.update(int(v) for v in s.get("outcomes", {}).values())

        # Derived expedited-reporting figures (ICH E2A): 7-day = fatal,
        # 15-day = serious - fatal. These are legitimate derived numbers.
        fatal = int(s.get("outcomes", {}).get("fatal", 0))
        serious = int(s.get("serious_vs_non_serious", {}).get("serious", 0))
        allowed.add(fatal)
        allowed.add(max(serious - fatal, 0))

        # ICH E2A expedited reporting day constants (7-day / 15-day) may
        # legitimately appear in the compliance narrative.
        allowed.update({7, 15})

        monthly = s.get("temporal_trends", {}).get("monthly_counts", {})
        allowed.update(int(v) for v in monthly.values())
        allowed.add(len(monthly))
        for k in monthly:
            for part in re.findall(r"\d{4}|\d{1,2}", str(k)):
                allowed.add(int(part))

        # Derived label-review figures (preliminary, computation-based):
        # reported_reactions / unexpected_reports / expected_reports are
        # legitimate derived numbers that the narrative may cite.
        try:
            from src.domain import DomainKnowledge, compute_label_review
            domain = DomainKnowledge(label_path="config/label.json",
                                     soc_map_path="config/soc_map.json")
            lr = compute_label_review(s.get("common_reactions", []), domain)
            for group in lr["groups"].values():
                allowed.update(int(r["count"]) for r in group)
            allowed.update(int(v) for v in lr["totals"].values())
        except Exception:
            pass

        for date_str in (s.get("temporal_trends", {}).get("earliest", ""),
                         s.get("temporal_trends", {}).get("latest", "")):
            for part in re.findall(r"\d+", str(date_str)):
                allowed.add(int(part))

        return allowed

    def expected_figures(self) -> List[Tuple[str, int]]:
        """The key figures that MUST appear in the report."""
        figures = []
        s = self.stats
        figures.append(("total cases", s.get("total_cases", 0)))
        figures.append(("unique patients", s.get("unique_cases", 0)))
        for k, v in s.get("serious_vs_non_serious", {}).items():
            figures.append((f"{k} cases", int(v)))
        for r in s.get("common_reactions", [])[:5]:
            figures.append((f"reaction {r['reaction']}", int(r["count"])))
        for k, v in list(s.get("outcomes", {}).items())[:5]:
            figures.append((f"outcome {k}", int(v)))
        return figures

    def validate(self, report_text: str) -> Dict[str, Any]:
        """Validate a report; returns a structured result with pass/fail."""
        lines = report_text.split("\n")

        heading_idx = [i for i, l in enumerate(lines) if l.startswith("## ")]
        section_idx = [i for i, l in enumerate(lines) if l.startswith("## ") and not l.startswith("## Product:")]
        start = section_idx[0] if section_idx else (heading_idx[0] if heading_idx else 0)
        end = len(lines)
        for i, l in enumerate(lines):
            if l.strip().startswith("## Appendix"):
                end = i
                break

        header = "\n".join(lines[:start])
        narrative = "\n".join(lines[start:end])
        header_numbers = {int(x) for x in re.findall(r"\d+", header)}

        issues = []

        missing = []
        narrative_flat = re.sub(r"(?<=\d),(?=\d)", "", narrative)
        for label, num in self.expected_figures():
            if str(num) not in narrative_flat:
                missing.append((label, num))
        if missing:
            issues.append({"type": "missing_figure", "items": missing})

        untraced = []
        # Normalize comma-formatted numbers ("1,067" -> "1067") BEFORE
        # tokenizing, so they are not split into bogus "1" and "67" tokens.
        normalized = re.sub(r"(?<=\d),(?=\d)", "", narrative)
        for num in re.findall(r"\d+", normalized):
            n = int(num)
            if n > 0 and n not in self.allowed_numbers and n not in header_numbers:
                untraced.append(n)
        if untraced:
            issues.append({"type": "untraced_number", "items": sorted(set(untraced))})

        return {
            "passed": not issues,
            "issues": issues,
            "expected_figures": self.expected_figures(),
        }

    def validate_file(self, report_path: str) -> Dict[str, Any]:
        return self.validate(Path(report_path).read_text(encoding="utf-8"))
