#!/usr/bin/env python3
"""
Main entry point for PADER Report Generation System.
"""
import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from src.config import ReportConfig
from src.pader_pipeline import PADERPipeline
from src.validator import ReportValidator
from src.evaluator import ReportEvaluator


def main():
    parser = argparse.ArgumentParser(
        description="Generate PADER (Periodic Adverse Drug Experience Report) from adverse event data"
    )
    parser.add_argument(
        "--data",
        type=str,
        help="Path to CSV/XLSX data file (overrides config data_path)"
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config/padr.json",
        help="Path to report configuration JSON (default: config/padr.json)"
    )
    parser.add_argument(
        "--output",
        type=str,
        default="output",
        help="Output directory for generated report (default: output)"
    )
    parser.add_argument(
        "--review",
        action="store_true",
        help="Generate with human-in-the-loop review instructions"
    )
    parser.add_argument(
        "--validate",
        action="store_true",
        help="Run automated numerical grounding validation after generation (hard gate)"
    )
    parser.add_argument(
        "--evaluate",
        action="store_true",
        help="Run the quality evaluation harness (grounding, coverage, artifacts, structure, readability)"
    )
    parser.add_argument(
        "--judge",
        action="store_true",
        help="Additionally score the report with LLM-as-judge (subjective; requires --evaluate)"
    )
    parser.add_argument(
        "--provider",
        type=str,
        choices=["google", "mock"],
        help="Override LLM provider (mock = deterministic offline runs)"
    )

    args = parser.parse_args()

    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)-7s %(name)s: %(message)s",
    )

    # Load configuration
    config_path = Path(args.config)
    if config_path.exists():
        config = ReportConfig.from_file(str(config_path))
    else:
        print(f"Warning: config file not found ({config_path}); using defaults")
        config = ReportConfig.padr()

    if args.data:
        config.data_path = args.data
    if args.provider:
        config.llm.provider = args.provider

    # Validate data file exists
    data_path = Path(config.data_path)
    if not data_path.exists():
        print(f"Error: Data file not found: {data_path}")
        sys.exit(1)
    if not data_path.suffix.lower() in (".csv", ".xlsx"):
        print(f"Error: Unsupported file type '{data_path.suffix}'. Expected .csv or .xlsx.")
        sys.exit(1)

    # Run pipeline
    pipeline = PADERPipeline(
        data_path=str(data_path),
        output_dir=args.output,
        config=config,
    )

    try:
        if args.review:
            result = pipeline.generate_with_review()
            print(f"\nReview instructions: {result['review_path']}")
        else:
            result = pipeline.run()
            print(f"\nReport generated: {result}")
    except ValueError as e:
        print(f"\nError: {e}")
        sys.exit(1)
    except Exception as e:
        print(f"\nPipeline failed: {e}")
        print("Check that GOOGLE_API_KEY is set in .env and you have network access.")
        sys.exit(1)

    # Optional automated grounding gate
    if args.validate:
        report_text = Path(result if isinstance(result, str) else result["report_path"]).read_text(encoding="utf-8")
        validator = ReportValidator(str(data_path), schema_map=config.schema_map)
        vresult = validator.validate(report_text)
        if vresult["passed"]:
            print("\nValidation: PASS — every number in the report traces to the source data.")
        else:
            print("\nValidation: FAIL")
            for issue in vresult["issues"]:
                print(f"  - {issue['type']}: {issue['items']}")
            sys.exit(1)

    if args.evaluate:
        report_text = Path(result if isinstance(result, str) else result["report_path"]).read_text(encoding="utf-8")
        validator = ReportValidator(str(data_path), schema_map=config.schema_map)
        evaluator = ReportEvaluator(validator, config)
        metrics = evaluator.evaluate(report_text)
        judge = None
        if args.judge and config.llm.provider != "mock":
            from src.llm_generator import LLMGenerator
            judge = evaluator.llm_judge(report_text, LLMGenerator(config))
        ev_path = evaluator.write_report(
            report_text,
            str(Path(args.output) / "evaluation_report.md"),
            judge,
        )
        print(f"\nEvaluation: {ev_path}")
        print(f"  Coverage: {metrics['coverage']['coverage_pct']}%  "
              f"Artifacts: {metrics['artifacts']['count']}  "
              f"Overall pass: {metrics['overall_pass']}")
        if judge:
            print(f"  LLM-as-judge average: {judge['average']} / 5")


if __name__ == "__main__":
    main()
