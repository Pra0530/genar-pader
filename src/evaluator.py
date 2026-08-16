"""
Evaluation harness for generated PADER reports.

Produces measurable quality signals instead of asserted quality:
  1. grounding      - validator gate result, untraced numbers, missing figures
  2. coverage       - fraction of required figures present in the narrative
  3. artifacts      - leftover LLM drafting/thinking/bullet text in the final report
  4. structure      - all configured sections present, in order, with minimum length
  5. readability    - sentence length distribution, paragraph counts vs targets
  6. llm_judge      - OPTIONAL rubric score by the LLM itself (clearly labeled as
                      subjective; run with --evaluate --judge)
"""
import re
import json
from typing import Dict, Any, List
from pathlib import Path

from src.config import ReportConfig
from src.validator import ReportValidator
from src.llm_generator import LLMGenerator


class ReportEvaluator:
    """Computes quality metrics for a generated report."""

    # Transparent quality rubric (0-100). Every point is a measured quantity:
    #   grounding 30  - validator hard gate passes (30) or fails (0)
    #   coverage  20  - proportional to figure coverage %
    #   artifacts 20  - 0 artifacts = 20; -5 per artifact class, min 0
    #   structure 15  - all sections present (7.5) + in order (2.5) + min length (5)
    #   readability 15 - avg sentence 15-35 words (10) + long-sentence pct <= 20 (5)
    SCORE_RUBRIC = {
        "grounding": 30,
        "coverage": 20,
        "artifacts": 20,
        "structure": 15,
        "readability": 15,
    }

    def __init__(self, validator: ReportValidator, config: ReportConfig):
        self.validator = validator
        self.config = config

    # ------------------------------------------------------------------ #
    # Deterministic metrics
    # ------------------------------------------------------------------ #
    def evaluate(self, report_text: str) -> Dict[str, Any]:
        ground = self.validator.validate(report_text)
        coverage = self._coverage(ground)
        artifacts = self._artifacts(report_text)
        structure = self._structure(report_text)
        readability = self._readability(report_text)
        metrics = {
            "grounding": ground,
            "coverage": coverage,
            "artifacts": artifacts,
            "structure": structure,
            "readability": readability,
            "overall_pass": ground["passed"] and structure["all_sections_present"]
                            and artifacts["count"] == 0,
        }
        metrics["quality_score"] = self.quality_score(metrics)
        return metrics

    def quality_score(self, metrics: Dict[str, Any]) -> Dict[str, Any]:
        """Compute the 0-100 quality score from measured metrics."""
        parts = {}

        parts["grounding"] = 30 if metrics["grounding"]["passed"] else 0

        c = metrics["coverage"]
        parts["coverage"] = round(c["coverage_pct"] * 20 / 100, 1)

        parts["artifacts"] = max(20 - 5 * metrics["artifacts"]["count"], 0)

        s = metrics["structure"]
        parts["structure"] = (
            7.5 if s["all_sections_present"] else 0
        ) + (2.5 if s["in_order"] else 0) + (
            5 if all(s["min_length_ok"].values()) else 0
        )

        r = metrics["readability"]
        avg_ok = 15 <= r["avg_words_per_sentence"] <= 35 if r["sentence_count"] else False
        long_ok = r["long_sentence_pct"] <= 20
        parts["readability"] = (10 if avg_ok else 0) + (5 if long_ok else 0)

        total = round(sum(parts.values()), 1)
        return {
            "total": total,
            "max": 100,
            "breakdown": parts,
            "rubric": self.SCORE_RUBRIC,
            "note": "Computed from measured metrics; 100 = every gate passes.",
        }

    def _coverage(self, ground: Dict[str, Any]) -> Dict[str, Any]:
        expected = len(ground["expected_figures"])
        missing = 0
        for issue in ground.get("issues", []):
            if issue["type"] == "missing_figure":
                missing = len(issue["items"])
        return {
            "expected_figures": expected,
            "missing": missing,
            "coverage_pct": round(100 * (expected - missing) / max(expected, 1), 1),
        }

    def _artifacts(self, report_text: str) -> Dict[str, Any]:
        text = self._narrative_only(report_text)
        patterns = {
            "thinking_block": r"<thinking>.*?</thinking>",
            "draft_label": r"\*?(Paragraph|Para|Draft|Refining)\s*\d*.*?:",
            "planning_line": r"^(check|wait|note that|let me|i will|i need to|"
                             r"actually|ensure|perhaps|this is a (draft|first attempt)|"
                             r"self-correction|self correction)",
            "bullet_point": r"^\s*[*-]\s+\S",
            "verbatim_json": r'"reaction"\s*:',
        }
        found = {}
        for name, pattern in patterns.items():
            matches = re.findall(pattern, text, flags=re.IGNORECASE | re.MULTILINE)
            if matches:
                found[name] = len(matches)
        return {"count": sum(found.values()), "details": found}

    def _structure(self, report_text: str) -> Dict[str, Any]:
        sections = self.config.section_keys()
        titles = {k: self.config.section_title(k) for k in sections}
        found = {k: (f"## {t}" in report_text) for k, t in titles.items()}

        # order check: heading positions must be monotonically increasing
        positions = []
        for k in sections:
            pos = report_text.find(f"## {titles[k]}")
            if pos >= 0:
                positions.append(pos)
        in_order = positions == sorted(positions)

        # minimum length per section body (>= 3 sentences); section bodies
        # end at the next heading, an "---" separator, or the appendix
        min_len_ok = {}
        for k in sections:
            m = re.search(
                rf"## {re.escape(titles[k])}\n\n(.*?)(?=\n\n---\s*\n\n## |\n\n## |\n\n## Appendix|$)",
                report_text, flags=re.DOTALL)
            body = m.group(1) if m else ""
            min_len_ok[k] = len(re.findall(r"[.!?](\s|$)", body)) >= 3
        return {
            "all_sections_present": all(found.values()),
            "in_order": in_order,
            "present": found,
            "min_length_ok": min_len_ok,
        }

    def _readability(self, report_text: str) -> Dict[str, Any]:
        narrative = self._narrative_only(report_text)
        sentences = [s for s in re.split(r"(?<=[.!?])\s+", narrative) if len(s) > 10]
        if not sentences:
            return {"sentence_count": 0, "avg_words_per_sentence": 0.0,
                    "long_sentence_pct": 0.0}
        word_counts = [len(s.split()) for s in sentences]
        long_pct = 100 * sum(1 for w in word_counts if w > 40) / len(word_counts)
        return {
            "sentence_count": len(sentences),
            "avg_words_per_sentence": round(sum(word_counts) / len(word_counts), 1),
            "long_sentence_pct": round(long_pct, 1),
            "words": sum(word_counts),
        }

    def _narrative_only(self, report_text: str) -> str:
        """Narrative sections only: header, appendix bullets, and footers excluded."""
        lines = report_text.split("\n")
        out = []
        for l in lines:
            if l.strip().startswith("## Appendix"):
                break
            if l.strip().startswith(("## ", "# ", "*Report generated")):
                continue
            out.append(l)
        return "\n".join(out)

    # ------------------------------------------------------------------ #
    # Optional LLM-as-judge (subjective; clearly labeled)
    # ------------------------------------------------------------------ #
    RUBRIC = (
        "Rate the following regulatory report excerpt 1-5 on each criterion:\n"
        "1. Grounding: every number is a fact from the data packet\n"
        "2. Completeness: covers all required content for its section\n"
        "3. Regulatory tone: formal, neutral, no marketing or alarmism\n"
        "4. No artifacts: no drafts, thinking, bullets, or meta text\n"
        "5. Clarity: concise, grammatical, well-structured sentences\n"
        "Reply with ONLY a JSON object: {\"grounding\":n,\"completeness\":n,"
        "\"tone\":n,\"artifacts\":n,\"clarity\":n}"
    )

    def llm_judge(self, report_text: str, generator: LLMGenerator) -> Dict[str, Any]:
        """Score the report with the LLM itself (subjective rubric).

        Parsing is deliberately lenient: the judge model (Gemma) often drafts
        its reasoning instead of emitting strict JSON, so scores are extracted
        with a "key": n pattern anywhere in the response. If nothing parseable
        is returned, the judge reports itself as unavailable rather than
        fabricating scores.
        """
        excerpt = report_text[:12000]
        raw = generator._call_provider(f"{self.RUBRIC}\n\nREPORT:\n{excerpt}", {})
        scores = {}
        for key, val in re.findall(
                r'"(grounding|completeness|tone|artifacts|clarity)"\s*:\s*([0-5])',
                raw, flags=re.IGNORECASE):
            scores[key.lower()] = int(val)
        if not scores:
            m = re.search(r"\{.*\}", raw, flags=re.DOTALL)
            if m:
                try:
                    scores = json.loads(m.group(0))
                    scores = {k: v for k, v in scores.items()
                              if isinstance(v, (int, float))}
                except json.JSONDecodeError:
                    scores = {}
        numeric = {k: v for k, v in scores.items() if isinstance(v, (int, float))}
        avg = round(sum(numeric.values()) / len(numeric), 2) if numeric else None
        return {
            "scores": numeric,
            "average": avg,
            "warning": "Subjective LLM-as-judge score; treat as advisory only."
                       if avg is not None else
                       "Judge model returned no parseable scores; unavailable "
                       "(do not treat absence of a score as a pass).",
        }

    def write_report(self, report_text: str, evaluator_path: str,
                     llm_judge: Dict[str, Any] | None = None) -> str:
        metrics = self.evaluate(report_text)
        lines = ["# Evaluation Report", ""]
        q = metrics["quality_score"]
        lines.append("## Quality Score")
        lines.append(f"- **{q['total']} / {q['max']}** ({q['note']})")
        lines.append(f"- Breakdown: {q['breakdown']}")
        lines.append(f"- Rubric: {q['rubric']}")
        lines.append("")
        g = metrics["grounding"]
        lines.append("## Grounding (deterministic)")
        lines.append(f"- Pass: {g['passed']}")
        for issue in g.get("issues", []):
            lines.append(f"- {issue['type']}: {issue['items']}")
        c = metrics["coverage"]
        lines.append(f"- Coverage: {c['coverage_pct']}% ({c['expected_figures'] - c['missing']}/{c['expected_figures']} figures)")
        lines.append("")
        a = metrics["artifacts"]
        lines.append("## Artifacts")
        lines.append(f"- Count: {a['count']} ({a['details']})")
        lines.append("")
        s = metrics["structure"]
        lines.append("## Structure")
        lines.append(f"- All sections present: {s['all_sections_present']}, in order: {s['in_order']}")
        lines.append(f"- Min length ok: {s['min_length_ok']}")
        lines.append("")
        r = metrics["readability"]
        lines.append("## Readability")
        lines.append(f"- Sentences: {r['sentence_count']}, avg words/sentence: {r['avg_words_per_sentence']}, long (>40w): {r['long_sentence_pct']}%")
        lines.append("")
        if llm_judge:
            lines.append("## LLM-as-judge (subjective)")
            lines.append(f"- Average: {llm_judge['average']} / 5")
            lines.append(f"- Scores: {llm_judge['scores']}")
            lines.append(f"- {llm_judge['warning']}")
            lines.append("")
        Path(evaluator_path).write_text("\n".join(lines), encoding="utf-8")
        return str(evaluator_path)