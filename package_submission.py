#!/usr/bin/env python3
"""
Package the challenge submission as a ZIP file.
Usage: python package_submission.py
"""
import os
import zipfile
from pathlib import Path
from datetime import datetime


def create_submission_zip():
    """Create a ZIP file for challenge submission."""
    
    project_root = Path(__file__).parent
    output_dir = project_root / "output"
    output_dir.mkdir(exist_ok=True)
    
    # ZIP filename (per Submission Guide: firstname_lastname_genar_challenge.zip)
    zip_name = output_dir / f"praphul_ragampeta_genar_challenge.zip"
    
    # Files to include
    include_patterns = [
        "src/**/*.py",
        "prompts/**/*",
        "config/*.json",
        "scripts/**/*",
        "main.py",
        "requirements.txt",
        "README.md",
        "architecture.md",
        "version1_design.md",
        "CHANGELOG.md",
        "VERSION",
        ".gitignore",
        ".github/workflows/ci.yml",
        "output/PADER_Bisoprolol_Report.md",
        "output/evaluation_report.md",
    ]
    
    # Files to exclude
    exclude_patterns = [
        "__pycache__",
        "*.pyc",
        ".env",
        ".DS_Store",
        "data/*.csv",
        "*.pdf",
        "output/REVIEW_INSTRUCTIONS.md",
    ]
    
    print(f"Creating submission ZIP: {zip_name}")
    
    with zipfile.ZipFile(zip_name, 'w', zipfile.ZIP_DEFLATED) as zf:
        # Add specific files
        files_to_add = [
            "main.py",
            "requirements.txt",
            "README.md",
            "architecture.md",
            "version1_design.md",
            "CHANGELOG.md",
            "VERSION",
            ".gitignore",
        ]
        
        for f in files_to_add:
            file_path = project_root / f
            if file_path.exists():
                zf.write(file_path, f)
                print(f"  Added: {f}")
        
        # Add src directory
        src_dir = project_root / "src"
        for py_file in src_dir.glob("**/*.py"):
            if "__pycache__" not in str(py_file):
                arcname = f"src/{py_file.relative_to(src_dir)}"
                zf.write(py_file, arcname)
                print(f"  Added: {arcname}")

        # Add tests directory
        tests_dir = project_root / "tests"
        if tests_dir.exists():
            for py_file in tests_dir.glob("*.py"):
                if "__pycache__" not in str(py_file):
                    arcname = f"tests/{py_file.name}"
                    zf.write(py_file, arcname)
                    print(f"  Added: {arcname}")

        # Add .env.example (no secrets)
        env_example = project_root / ".env.example"
        if env_example.exists():
            zf.write(env_example, ".env.example")
            print("  Added: .env.example")

        # Add config directory (report configuration JSON)
        config_dir = project_root / "config"
        if config_dir.exists():
            for cfg_file in config_dir.glob("*.json"):
                arcname = f"config/{cfg_file.name}"
                zf.write(cfg_file, arcname)
                print(f"  Added: {arcname}")

        # Add CI workflow
        ci_path = project_root / ".github" / "workflows" / "ci.yml"
        if ci_path.exists():
            zf.write(ci_path, ".github/workflows/ci.yml")
            print("  Added: .github/workflows/ci.yml")

        # Add scripts (secrets scanner, local CI gate)
        scripts_dir = project_root / "scripts"
        if scripts_dir.exists():
            for script_file in sorted(scripts_dir.glob("*.py")) + sorted(scripts_dir.glob("*.sh")):
                zf.write(script_file, f"scripts/{script_file.name}")
                print(f"  Added: scripts/{script_file.name}")

        # Add prompts directory
        prompts_dir = project_root / "prompts"
        if prompts_dir.exists():
            for prompt_file in prompts_dir.glob("*"):
                if prompt_file.is_file():
                    arcname = f"prompts/{prompt_file.name}"
                    zf.write(prompt_file, arcname)
                    print(f"  Added: {arcname}")
        
        # Add generated report at root as report_output.md (per Submission Guide)
        report_path = project_root / "output" / "PADER_Bisoprolol_Report.md"
        if report_path.exists():
            zf.write(report_path, "report_output.md")
            print(f"  Added: report_output.md")

        # Add evaluation report (evidence, not claims)
        eval_path = project_root / "output" / "evaluation_report.md"
        if eval_path.exists():
            zf.write(eval_path, "evaluation_report.md")
            print("  Added: evaluation_report.md")

        # Add version1 design doc under version1/ (per Submission Guide)
        v1_path = project_root / "version1_design.md"
        if v1_path.exists():
            zf.write(v1_path, "version1/design.md")
            print(f"  Added: version1/design.md")
    
    # Check file size
    zip_size = zip_name.stat().st_size
    zip_size_mb = zip_size / (1024 * 1024)
    
    print(f"\n{'='*50}")
    print(f"ZIP Created: {zip_name}")
    print(f"Size: {zip_size_mb:.2f} MB")
    
    if zip_size_mb > 30:
        print("WARNING: ZIP exceeds 30MB limit!")
    else:
        print("Size check: PASS (<30MB)")
    
    print(f"{'='*50}")
    
    return str(zip_name)


if __name__ == "__main__":
    create_submission_zip()
