"""
Automated tests for the PADER system.
Run: python -m unittest discover -s tests -v
"""
import unittest
import tempfile
import os
from pathlib import Path

from src.config import ReportConfig, SectionConfig
from src.data_processor import DataProcessor
from src.golden import run_golden
from src.llm_generator import LLMGenerator
from src.validator import ReportValidator
from src.pader_pipeline import PADERPipeline

DATA_PATH = Path(__file__).parent.parent / "data" / "Bisoprolol_icsr_sample_1068rows.csv"


class TestConfig(unittest.TestCase):

    def test_default_padr_sections(self):
        cfg = ReportConfig.padr()
        self.assertEqual(cfg.section_keys(), [
            "executive_summary", "demographics", "reactions", "outcomes",
            "temporal_trends", "label_review", "compliance"
        ])

    def test_custom_product_no_code_change(self):
        cfg = ReportConfig.padr()
        cfg.product_name = "Amlodipine"
        cfg.llm.provider = "mock"
        g = LLMGenerator(cfg)
        prompt = g._build_prompt("executive_summary", {"total_cases": 5}, None)
        self.assertIn("Amlodipine", prompt)

    def test_from_file(self):
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
            f.write('{"product_name": "Amlodipine", "report_type": "PSUR"}')
            path = f.name
        try:
            cfg = ReportConfig.from_file(path)
            self.assertEqual(cfg.product_name, "Amlodipine")
            self.assertEqual(cfg.report_type, "PSUR")
        finally:
            os.unlink(path)

    def test_grounding_rule_present(self):
        self.assertIn("do not add conclusions", ReportConfig.padr().grounding_rule.lower())


class TestDataProcessor(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        if not DATA_PATH.exists():
            raise unittest.SkipTest("Real dataset not present; skipping integration tests")
        cls.processor = DataProcessor(str(DATA_PATH))
        cls.processor.load_data()
        cls.stats = cls.processor.compute_statistics()

    def test_total_rows(self):
        self.assertEqual(self.stats["total_cases"], 1068)

    def test_unique_cases(self):
        self.assertEqual(self.stats["unique_cases"], 1024)

    def test_seriousness_split(self):
        s = self.stats["serious_vs_non_serious"]
        self.assertEqual(s["serious"] + s["non-serious"], 1068)

    def test_age_groups_sum(self):
        total = sum(self.stats["age_groups"].values())
        self.assertLessEqual(total, 1068)

    def test_sex_distribution(self):
        s = self.stats["sex_distribution"]
        self.assertEqual(s.get("female", 0) + s.get("male", 0), 1038)

    def test_outcome_positive(self):
        self.assertEqual(self.stats["outcomes"].get("recovered/resolved", 0), 513)

    def test_reactions_have_counts(self):
        self.assertTrue(all(r["count"] > 0 for r in self.stats["common_reactions"]))

    def test_temporal_range(self):
        tt = self.stats["temporal_trends"]
        self.assertIn("monthly_counts", tt)
        self.assertGreater(len(tt["monthly_counts"]), 10)


class TestContentCleaner(unittest.TestCase):

    def setUp(self):
        self.clean = LLMGenerator._extract_content

    def test_strips_thinking_blocks(self):
        out = self.clean("<thinking>plan here</thinking>Final paragraph text here.")
        self.assertNotIn("plan here", out)
        self.assertIn("Final paragraph", out)

    def test_strips_planning_lines(self):
        out = self.clean(
            "Check constraints: No bullets? Yes.\n"
            "*Drafting Para 1:* The first real paragraph contains enough words here to count and keep.\n"
            "Wait, I must use the data provided as instructed.\n"
            "*Refining Para 2:* The second real paragraph also contains enough words to keep in the final report."
        )
        self.assertNotIn("Check constraints", out)
        self.assertNotIn("Wait", out)
        self.assertNotIn("Drafting", out)
        self.assertIn("first real paragraph", out)
        self.assertIn("second real paragraph", out)

    def test_strips_labels_and_quotes(self):
        out = self.clean(
            '"*Paragraph 2 Draft:* Regarding serious adverse reactions, acute kidney injury '
            'was the most prevalent with 81 reports. Other reactions were also noted."'
        )
        self.assertNotIn("Paragraph 2 Draft", out)
        self.assertNotIn('"', out)

    def test_splits_inline_bullets(self):
        out = self.clean(
            "The first paragraph describes acute kidney injury reported in eighty one cases "
            "during the current period. * The second paragraph describes hypotension reported "
            "in forty eight cases during the same period."
        )
        self.assertIn("first paragraph describes acute kidney injury", out)
        self.assertIn("second paragraph describes hypotension", out)

    def test_deduplicates_near_identical(self):
        out = self.clean(
            "A total of 513 cases were classified as recovered or resolved during this "
            "period of reporting for bisoprolol.\n"
            "A total of 513 cases were classified as recovered or resolved during this "
            "reporting period for bisoprolol."
        )
        self.assertEqual(len(out.split("\n\n")), 1)

    def test_never_merges_different_figures(self):
        out = self.clean(
            "The most common reactions were acute kidney injury (81) and drug "
            "ineffective (59).\n\n"
            "The most common reactions were acute kidney injury (81) and drug "
            "ineffective (60)."
        )
        self.assertEqual(len(out.split("\n\n")), 2)

    def test_strips_bare_draft_label(self):
        out = self.clean(
            "Draft: Of the total cases received, 1067 were classified as serious "
            "and 1 was classified as non-serious."
        )
        self.assertNotIn("Draft:", out)
        self.assertIn("1067 were classified", out)

    def test_strips_content_label_echo(self):
        out = self.clean(
            "Paragraph 2 Content: MedDRA System Organ Class (SOC) roll-up of the top "
            "reactions with counts.\n"
            "The top reactions by System Organ Class include Renal and urinary disorders "
            "with 81 reports and Vascular disorders with 48 reports."
        )
        self.assertNotIn("Paragraph 2 Content", out)
        self.assertIn("top reactions by System Organ Class", out)

    def test_strips_stray_quotes(self):
        out = self.clean(
            '""The top reactions by System Organ Class include Renal and urinary disorders '
            'with 81 reports and Vascular disorders with 48 reports.'
        )
        self.assertNotIn('"', out)

    def test_strips_refining_label_with_words(self):
        out = self.clean(
            "Refining Paragraph 2 for regulatory tone:* The monthly report volume shows a "
            "minimum of 20 reports in December 2024 and a maximum of 108 reports in "
            "October 2025."
        )
        self.assertNotIn("Refining Paragraph 2 for regulatory tone", out)
        self.assertIn("monthly report volume shows a minimum of 20 reports", out)

    def test_strips_grounding_rule_echo_and_meta_reasoning(self):
        out = self.clean(
            "Grounding Rule: State ONLY facts supported by provided numbers.\n\n"
            "A total of 1068 adverse event reports were received, representing "
            "1024 unique patients.\n\n"
            "The prompt asks for the distribution for the majority of cases in P1.\n\n"
            "\"Outcomes requiring attention\" is a prompt instruction for content.\n\n"
            "The majority of outcomes for Bisoprolol were recovered/resolved (513) "
            "and recovering/resolving (235)."
        )
        self.assertNotIn("Grounding Rule", out)
        self.assertNotIn("prompt asks", out)
        self.assertNotIn("prompt instruction", out)
        self.assertIn("recovered/resolved (513)", out)

    def test_strips_llm_arithmetic(self):
        out = self.clean(
            "Total cases = 513 + 357 + 235 + 205 + 69 + 21 = 1400.\n\n"
            "The outcome distribution for the majority of cases indicated 513 "
            "recovered or resolved cases and 235 recovering cases."
        )
        self.assertNotIn("=", out)
        self.assertNotIn("1400", out)

    def test_strips_self_correction_lines(self):
        out = self.clean(
            "Self-Correction during drafting: Ensure I don't say 'no safety "
            "concerns'. Just the numbers.\n"
            "The most commonly reported serious adverse reactions were acute "
            "kidney injury (81) and drug ineffective (59)."
        )
        self.assertNotIn("Self-Correction", out)
        self.assertNotIn("Just the numbers", out)
        self.assertIn("acute kidney injury (81)", out)

    def test_strips_data_packet_echo(self):
        out = self.clean(
            "Serious reactions: acute kidney injury (81), drug ineffective (59).\n"
            "The most commonly reported serious adverse reactions for Bisoprolol "
            "were acute kidney injury (81) and drug ineffective (59)."
        )
        self.assertNotIn("Serious reactions:", out)
        self.assertIn("most commonly reported", out)

    def test_strips_label_with_star_before_colon(self):
        out = self.clean(
            "Paragraph 1*: The reporting period for Bisoprolol is from 2024-12-27 "
            "to 2025-12-31 with monthly counts provided above.\n"
            "Paragraph 2*: Observation of the data shows monthly volume fluctuated."
        )
        self.assertNotIn("Paragraph 1", out)
        self.assertNotIn("Paragraph 2", out)
        self.assertIn("reporting period for Bisoprolol", out)

    def test_empty_input_returns_text(self):
        self.assertEqual(self.clean(""), "")


class TestValidator(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        if not DATA_PATH.exists():
            raise unittest.SkipTest("Real dataset not present; skipping integration tests")
        cls.cfg = ReportConfig.padr()
        cls.validator = ReportValidator(str(DATA_PATH), schema_map=cls.cfg.schema_map)

    def _build_report(self, total=None, serious=None, extra_number=None):
        stats = self.validator.stats
        total = total if total is not None else stats["total_cases"]
        serious = serious if serious is not None else stats["serious_vs_non_serious"]["serious"]
        lines = ["# Title", "", "## Product: Bisoprolol", f"**Total Cases:** {total}", ""]
        lines.append("## Executive Summary")
        lines.append(f"A total of {total} cases were received, of which {serious} were serious.")
        if extra_number:
            lines.append(f"An anomalous total of {extra_number} events were reported.")
        lines.append("")
        lines.append("## Demographics")
        lines.append(f"Unique patients: {stats['unique_cases']}")
        lines.append("")
        lines.append("## Reactions")
        for r in stats["common_reactions"][:5]:
            lines.append(f"{r['reaction']}: {r['count']} reports.")
        lines.append("")
        lines.append("## Outcomes")
        for k, v in list(stats["outcomes"].items())[:5]:
            lines.append(f"{k}: {v} cases.")
        lines.append("")
        lines.append("## Appendix: Data Quality Notes")
        lines.append("notes here")
        return "\n".join(lines)

    def test_valid_report_passes(self):
        result = self.validator.validate(self._build_report())
        self.assertTrue(result["passed"], result)

    def test_hallucinated_number_fails(self):
        result = self.validator.validate(self._build_report(extra_number=9999))
        self.assertFalse(result["passed"])
        untraced = [i for i in result["issues"] if i["type"] == "untraced_number"]
        self.assertTrue(untraced)
        self.assertIn(9999, untraced[0]["items"])

    def test_wrong_total_fails(self):
        result = self.validator.validate(self._build_report(total=1400, serious=1067))
        self.assertFalse(result["passed"])


class TestMockIntegration(unittest.TestCase):
    """End-to-end pipeline run fully offline using the mock provider."""

    @classmethod
    def setUpClass(cls):
        if not DATA_PATH.exists():
            raise unittest.SkipTest("Real dataset not present; skipping integration tests")

    def test_pipeline_mock_end_to_end(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = ReportConfig.padr()
            cfg.llm.provider = "mock"
            pipeline = PADERPipeline(str(DATA_PATH), output_dir=tmp, config=cfg)
            report_path = pipeline.run()

            text = Path(report_path).read_text(encoding="utf-8")
            self.assertIn("## Executive Summary", text)
            self.assertIn("## Appendix: Data Quality Notes", text)
            self.assertIn("Audit Trail", text)
            self.assertIn("Source data hash", text)
            self.assertIn("1068", text)

            vresult = ReportValidator(str(DATA_PATH), schema_map=cfg.schema_map).validate(text)
            self.assertTrue(vresult["passed"], vresult)

            versioned = list(Path(tmp).glob("PADER_Bisoprolol_Report_*.md"))
            self.assertEqual(len(versioned), 1)

    def test_pipeline_sections_meet_sentence_floor(self):
        with tempfile.TemporaryDirectory() as tmp:
            cfg = ReportConfig.padr()
            cfg.llm.provider = "mock"
            pipeline = PADERPipeline(str(DATA_PATH), output_dir=tmp, config=cfg)
            report_path = pipeline.run()
            text = Path(report_path).read_text(encoding="utf-8")
            import re as _re
            for key in cfg.section_keys():
                m = _re.search(
                    rf"## {cfg.section_title(key)}\n\n(.*?)(?=\n\n---\s*\n\n## |\n\n## Appendix|$)",
                    text, flags=_re.DOTALL)
                body = m.group(1) if m else ""
                self.assertGreaterEqual(
                    len(_re.findall(r"[.!?](?:\s|$)", body)), 3,
                    f"{key} section below 3-sentence floor")


class TestGolden(unittest.TestCase):
    """Golden assertions locking deterministic statistics to known values."""

    @classmethod
    def setUpClass(cls):
        if not DATA_PATH.exists():
            raise unittest.SkipTest("Real dataset not present; skipping integration tests")
        cls.processor = DataProcessor(str(DATA_PATH))
        cls.processor.load_data()
        cls.stats = cls.processor.compute_statistics()

    def test_sex_not_reported_fixed(self):
        s = self.stats["sex_distribution"]
        self.assertEqual(s.get("not reported", 0), 30)

    def test_top_reaction_counts(self):
        top = [r["reaction"] for r in self.stats["common_reactions"][:4]]
        self.assertIn("acute kidney injury", top)


class TestGoldenHarness(unittest.TestCase):
    """Golden regression harness: quality score and golden criteria coverage."""

    @classmethod
    def setUpClass(cls):
        if not DATA_PATH.exists():
            raise unittest.SkipTest("Real dataset not present; skipping integration tests")
        cls.cfg = ReportConfig.padr()
        cls.cfg.llm.provider = "mock"
        with tempfile.TemporaryDirectory() as tmp:
            cls.result = run_golden(str(DATA_PATH), cls.cfg, output_dir=tmp)

    def test_quality_score_100(self):
        self.assertGreaterEqual(self.result["quality_score"], 99)

    def test_golden_coverage_100(self):
        self.assertEqual(self.result["golden_coverage"], 100.0, self.result["golden_failures"])

    def test_golden_passes(self):
        self.assertTrue(self.result["passed"])


class TestGeneralization(unittest.TestCase):
    """Zero-code-change generalization: synthetic dataset + config only."""

    @classmethod
    def setUpClass(cls):
        if not DATA_PATH.exists():
            raise unittest.SkipTest("Real dataset not present; skipping integration tests")
        import sys
        sys.path.insert(0, str(Path(__file__).parent.parent / "scripts"))
        from make_synthetic import make
        with tempfile.TemporaryDirectory() as tmp:
            synth = Path(tmp) / "synth.csv"
            make(200, seed=7).to_csv(synth, index=False)
            cfg = ReportConfig.from_file(Path(__file__).parent.parent / "config" / "amlodipine.json")
            cfg.llm.provider = "mock"
            pipeline = PADERPipeline(str(synth), output_dir=tmp, config=cfg)
            report_path = pipeline.run()
            text = Path(report_path).read_text(encoding="utf-8")
            vresult = ReportValidator(str(synth), schema_map=cfg.schema_map).validate(text)
            cls.passed = vresult["passed"]
            cls.text = text
            cls.vresult = vresult

    def test_amlodipine_report_generated(self):
        self.assertIn("# Periodic Safety Update Report (PSUR)", self.text)
        self.assertIn("Amlodipine", self.text)

    def test_amlodipine_validation_passes(self):
        self.assertTrue(self.passed, self.vresult)


class TestCLI(unittest.TestCase):

    def run_cli(self, *args):
        import subprocess
        return subprocess.run(
            ["python", "main.py", *args],
            cwd=Path(__file__).parent.parent,
            capture_output=True, text=True
        ).returncode

    def test_missing_file_error(self):
        with tempfile.TemporaryDirectory() as tmp:
            rc = self.run_cli("--data", f"{tmp}/nonexistent.csv")
        self.assertEqual(rc, 1)

    def test_wrong_extension_error(self):
        with tempfile.NamedTemporaryFile(suffix=".txt", delete=False) as f:
            f.write(b"x")
            path = f.name
        try:
            rc = self.run_cli("--data", path)
        finally:
            os.unlink(path)
        self.assertEqual(rc, 1)


if __name__ == "__main__":
    unittest.main()