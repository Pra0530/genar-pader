"""
Domain knowledge layer for pharmacovigilance reporting.

Provides label-expectedness review, MedDRA SOC roll-ups, and expedited
reporting obligation computations. All outputs are DETERMINISTIC:
they combine the source data with curated configuration (product label,
SOC map) and never rely on the LLM for computation.

Every result is marked as a preliminary, computation-based observation that
requires qualified medical review before regulatory use.
"""
import json
from pathlib import Path
from typing import Dict, Any, List, Tuple


class DomainKnowledge:
    """Label + MedDRA knowledge for a product, loaded from configuration."""

    def __init__(self, label_path: str, soc_map_path: str):
        self.label = json.loads(Path(label_path).read_text(encoding="utf-8"))
        self.soc = json.loads(Path(soc_map_path).read_text(encoding="utf-8"))
        self.known_adrs = self.label.get("known_adrs", {})

    def expectedness(self, reaction: str) -> Dict[str, Any]:
        """Classify a reaction as expected/unexpected/not-an-adr vs the label."""
        r = reaction.strip().lower()
        if r in self.known_adrs:
            info = self.known_adrs[r]
            return {
                "reaction": reaction,
                "classification": "expected",
                "labeled_frequency": info.get("frequency", "Unknown"),
                "soc": info.get("soc", "Unmapped"),
            }
        if r in ("drug ineffective", "drug interaction", "off label use"):
            return {
                "reaction": reaction,
                "classification": "not_an_adr",
                "labeled_frequency": "N/A",
                "soc": self.soc.get("soc_map", {}).get(r, "Unmapped"),
            }
        return {
            "reaction": reaction,
            "classification": "unexpected",
            "labeled_frequency": "Not listed in curated label",
            "soc": self.soc.get("soc_map", {}).get(r, "Unmapped"),
        }

    def soc_for(self, reaction: str) -> str:
        return self.soc.get("soc_map", {}).get(reaction.strip().lower(), "Unmapped")


def compute_label_review(reactions: List[Dict[str, Any]], knowledge: DomainKnowledge) -> Dict[str, Any]:
    """Split reported reactions into expected / unexpected / not-an-ADR groups."""
    groups = {"expected": [], "unexpected": [], "not_an_adr": []}
    for item in reactions:
        verdict = knowledge.expectedness(item["reaction"])
        groups[verdict["classification"]].append({**item, **verdict})
    for key in groups:
        groups[key].sort(key=lambda x: -x["count"])
    totals = {
        "reported_reactions": sum(r["count"] for r in reactions),
        "unexpected_reports": sum(r["count"] for r in groups["unexpected"]),
        "expected_reports": sum(r["count"] for r in groups["expected"]),
    }
    return {
        "groups": groups,
        "totals": totals,
        "caveat": "Preliminary label review computed from a curated label subset; "
                  "requires qualified medical review against the current authorized label.",
    }


def compute_soc_rollup(reactions: List[Dict[str, Any]], knowledge: DomainKnowledge) -> List[Dict[str, Any]]:
    """Roll reported reactions up to MedDRA System Organ Classes."""
    rollup: Dict[str, int] = {}
    for item in reactions:
        soc = knowledge.soc_for(item["reaction"])
        if soc != "Unmapped":
            rollup[soc] = rollup.get(soc, 0) + item["count"]
    return [{"soc": k, "count": v} for k, v in
            sorted(rollup.items(), key=lambda x: -x[1])]


def compute_expedited_reporting(serious: int, non_serious: int, fatal: int) -> Dict[str, Any]:
    """ICH E2A expedited reporting obligations derived from the data.

    - Fatal (and life-threatening) serious cases: 7 calendar days
    - All other serious cases: 15 calendar days
    Note: computed as *obligations* based on reported data; actual compliance
    requires case-level medical assessment.
    """
    seven_day = fatal
    fifteen_day = max(serious - fatal, 0)
    return {
        "serious_cases": serious,
        "fatal_cases": fatal,
        "seven_day_obligations": seven_day,
        "fifteen_day_obligations": fifteen_day,
        "total_expedited_obligations": seven_day + fifteen_day,
        "caveat": "Obligations computed from reported seriousness/outcome flags; "
                  "individual cases require medical review (e.g., life-threatening "
                  "criteria are not available in this dataset).",
    }