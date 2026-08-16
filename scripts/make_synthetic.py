#!/usr/bin/env python3
"""
Generate a synthetic ICSR dataset for a DIFFERENT product (Amlodipine) with a
DIFFERENT column schema, to prove the config-driven generalization claim:
new product + new report type + new vendor schema = configuration change only,
zero code changes.

Usage: python scripts/make_synthetic.py [rows] [out.csv]
Deterministic (fixed seed) so CI results are reproducible.
"""
import random
import sys
from pathlib import Path

import pandas as pd

REACTIONS = [
    ("peripheral oedema", 60), ("headache", 55), ("flushing", 45),
    ("dizziness", 40), ("palpitations", 38), ("fatigue", 30),
    ("nausea", 25), ("rash", 20),
]
COUNTRIES = ["us", "uk", "de", "fr", "es", "ca", "au"]
OUTCOMES = ["recovered", "recovering", "unknown", "not recovered", "fatal"]


def make(rows: int = 500, seed: int = 42) -> pd.DataFrame:
    rng = random.Random(seed)
    data = []
    for i in range(rows):
        # Deliberately different column names than the Bisoprolol ICSR schema
        # (exercises the config schema_map).
        n_reactions = rng.choices([1, 2, 3], weights=[70, 25, 5])[0]
        pts = [r[0] for r in rng.choices(REACTIONS, k=n_reactions)]
        serious = rng.random() < 0.9
        outcome = rng.choices(OUTCOMES, weights=[50, 25, 15, 5, 5])[0]
        sex = rng.choices(["F", "M", "nan"], weights=[48, 48, 4])[0]
        data.append({
            "report_id": f"AMP-{10000 + i}",
            "age_years": rng.choices([None] + list(range(1, 96)),
                                     weights=[10] + [1] * 95)[0],
            "patient_sex": sex,
            "reporter_country": rng.choice(COUNTRIES),
            "meddra_pt": ", ".join(pts),
            "outcome_txt": outcome,
            "seriousness_flag": "serious" if serious else "not serious",
            "received_date": f"{rng.randint(2024, 2025)}{rng.randint(1, 12):02d}{rng.randint(1, 28):02d}",
        })
    return pd.DataFrame(data)


def main() -> None:
    rows = int(sys.argv[1]) if len(sys.argv) > 1 else 500
    out = sys.argv[2] if len(sys.argv) > 2 else "data/amlodipine_synthetic.csv"
    df = make(rows)
    Path(out).parent.mkdir(exist_ok=True)
    df.to_csv(out, index=False)
    print(f"Synthetic Amlodipine dataset: {len(df)} rows -> {out}")


if __name__ == "__main__":
    main()