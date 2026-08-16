"""
Data processor for PADER report generation.
Handles data ingestion, cleaning, and deterministic computation.
"""
import pandas as pd
from typing import Dict, Any, List, Optional
from pathlib import Path


class DataProcessor:
    """Processes pharmaceutical adverse event data for PADER generation."""

    # Canonical columns the downstream analyses rely on.
    REQUIRED_COLUMNS = ["case_id", "age", "sex", "country", "reaction", "outcome", "receipt_date"]

    def __init__(self, data_path: str, schema_map: Optional[Dict[str, str]] = None):
        self.data_path = Path(data_path)
        self.schema_map = schema_map or {}
        self.df = None
        self.processed_data = {}

    def load_data(self) -> pd.DataFrame:
        """Load CSV data from file and normalize to canonical schema."""
        if self.data_path.suffix.lower() == ".xlsx":
            self.df = pd.read_excel(self.data_path)
        else:
            self.df = pd.read_csv(self.data_path)
        self._normalize_schema()
        return self.df

    def _normalize_schema(self) -> None:
        """Map ICSR/FAERS column names to canonical internal schema."""
        df = self.df
        col_map = {
            "safetyreportid": "case_id",
            "patient_patientonsetage": "age",
            "patient_patientsex": "sex",
            "primarysourcecountry": "country",
            "patient_reaction_reactionmeddrapt": "reaction",
            "patient_reaction_reactionoutcome": "outcome",
            "receiptdate": "receipt_date",
        }
        col_map.update(self.schema_map)
        df.rename(columns={k: v for k, v in col_map.items() if k in df.columns}, inplace=True)

        if "serious" in df.columns:
            df["serious"] = df["serious"].astype(str).str.lower().str.strip()
            df["serious"] = df["serious"].isin(["serious", "yes", "true", "1", "1.0"])

        for col in ("sex", "country", "reaction", "outcome"):
            if col in df.columns:
                df[col] = df[col].astype(str).str.lower().str.strip()
                if col == "sex":
                    df[col] = df[col].replace({"nan": "not reported", "": "not reported"})

        if "age" in df.columns:
            unit_col = "patient_patientonsetageunit"
            years = df[unit_col].astype(str).str.lower().eq("year") if unit_col in df.columns else pd.Series(True, index=df.index)
            months = df[unit_col].astype(str).str.lower().eq("month") if unit_col in df.columns else pd.Series(False, index=df.index)
            age_n = pd.to_numeric(df["age"], errors="coerce")
            df["age"] = age_n.where(years, age_n / 12).where(~months, age_n)

        if "receipt_date" in df.columns:
            rdates = pd.to_numeric(df["receipt_date"], errors="coerce")
            df["receipt_date"] = pd.to_datetime(rdates.astype("Int64").astype(str).str.replace(r"\.0$", "", regex=True), format="%Y%m%d", errors="coerce")

        self.df = df

    def validate_data(self) -> Dict[str, Any]:
        """Validate data quality and return validation results."""
        if self.df is None:
            raise ValueError("Data not loaded. Call load_data() first.")

        missing = self.df.isnull().sum()
        missing = {k: int(v) for k, v in missing[missing > 0].items()}
        validation = {
            "total_rows": int(len(self.df)),
            "columns": list(self.df.columns),
            "missing_values": missing,
            "unique_cases": int(self.df["case_id"].nunique()) if "case_id" in self.df.columns else None,
            "schema_issues": self.schema_validation(),
        }
        return validation

    def schema_validation(self) -> List[str]:
        """Report which canonical columns are missing / unexpected in the source."""
        issues = []
        if self.df is None:
            return ["data not loaded"]
        present = {c for c in self.REQUIRED_COLUMNS if c in self.df.columns}
        for col in self.REQUIRED_COLUMNS:
            if col not in present and col != "receipt_date":
                issues.append(f"missing canonical column: {col}")
        return issues

    def data_quality_report(self) -> Dict[str, Any]:
        """Produce a data quality annex (missing %, unparseable dates, bad units)."""
        if self.df is None:
            raise ValueError("Data not loaded. Call load_data() first.")
        n = len(self.df) or 1
        report = {"total_rows": int(len(self.df))}
        for col in ("case_id", "age", "sex", "country", "reaction", "outcome"):
            if col in self.df.columns:
                missing_n = int(self.df[col].isna().sum())
                report[f"missing_{col}"] = {"count": missing_n, "pct": round(100 * missing_n / n, 2)}
        if "receipt_date" in self.df.columns:
            missing_dates = int(self.df["receipt_date"].isna().sum())
            report["unparseable_dates"] = {"count": missing_dates, "pct": round(100 * missing_dates / n, 2)}
        if "patient_patientonsetageunit" in self.df.columns:
            valid_units = {"year", "month", "day"}
            bad_units = self.df["patient_patientonsetageunit"].astype(str).str.lower().str.strip()
            bad_units = bad_units[~bad_units.isin(valid_units) & (bad_units != "nan")]
            report["unrecognized_age_units"] = int(bad_units.shape[0])
        return report
    
    def compute_statistics(self) -> Dict[str, Any]:
        """Compute all required statistics for PADER report."""
        if self.df is None:
            raise ValueError("Data not loaded. Call load_data() first.")
        
        stats = {
            "total_cases": len(self.df),
            "unique_cases": self.df["case_id"].nunique() if "case_id" in self.df.columns else len(self.df),
            "serious_vs_non_serious": self._compute_seriousness(),
            "age_groups": self._compute_age_groups(),
            "sex_distribution": self._compute_sex_distribution(),
            "country_distribution": self._compute_country_distribution(),
            "common_reactions": self._compute_common_reactions(),
            "serious_reactions": self._compute_serious_reactions(),
            "outcomes": self._compute_outcomes(),
            "temporal_trends": self._compute_temporal_trends()
        }
        stats["fatal_cases"] = int(stats["outcomes"].get("fatal", 0))
        
        self.processed_data = stats
        return stats
    
    def _compute_seriousness(self) -> Dict[str, int]:
        """Compute serious vs non-serious breakdown."""
        if "serious" in self.df.columns:
            serious = self.df["serious"]
            if serious.dtype == bool:
                return {
                    "serious": int(serious.sum()),
                    "non-serious": int((~serious).sum())
                }
            return serious.value_counts().to_dict()
        elif "seriousness_criteria" in self.df.columns:
            serious_mask = self.df["seriousness_criteria"].notna()
            return {
                "serious": int(serious_mask.sum()),
                "non-serious": int((~serious_mask).sum())
            }
        return {"unknown": len(self.df)}
    
    def _compute_age_groups(self) -> Dict[str, int]:
        """Compute age group distribution."""
        if "age" not in self.df.columns:
            return {"unknown": len(self.df)}
        
        bins = [0, 18, 35, 55, 75, 100]
        labels = ["0-17", "18-34", "35-54", "55-74", "75+"]
        
        age_series = pd.to_numeric(self.df["age"], errors="coerce")
        age_groups = pd.cut(age_series, bins=bins, labels=labels, right=False)
        return age_groups.value_counts().sort_index().to_dict()
    
    def _compute_sex_distribution(self) -> Dict[str, int]:
        """Compute sex distribution."""
        if "sex" in self.df.columns:
            return self.df["sex"].value_counts().to_dict()
        return {"unknown": len(self.df)}
    
    def _compute_country_distribution(self) -> Dict[str, int]:
        """Compute country distribution."""
        if "country" in self.df.columns:
            return self.df["country"].value_counts().head(10).to_dict()
        return {"unknown": len(self.df)}
    
    def _compute_common_reactions(self, top_n: int = 10) -> List[Dict[str, Any]]:
        """Compute most common adverse reactions (splitting multi-reaction cells)."""
        if "reaction" in self.df.columns:
            exploded = self.df["reaction"].str.split(",", expand=False).explode().str.strip()
            reaction_counts = exploded.value_counts().head(top_n)
            return [{"reaction": r, "count": int(c)} for r, c in reaction_counts.items()]
        return []
    
    def _compute_serious_reactions(self, top_n: int = 10) -> List[Dict[str, Any]]:
        """Compute most common serious reactions."""
        if "reaction" in self.df.columns and "serious" in self.df.columns:
            serious_df = self.df[self.df["serious"] == True]
            exploded = serious_df["reaction"].str.split(",", expand=False).explode().str.strip()
            reaction_counts = exploded.value_counts().head(top_n)
            return [{"reaction": r, "count": int(c)} for r, c in reaction_counts.items()]
        return []
    
    def _compute_outcomes(self) -> Dict[str, int]:
        """Compute outcome distribution (deduping multi-outcome cells)."""
        if "outcome" in self.df.columns:
            outcomes = self.df["outcome"].str.split(",").apply(
                lambda xs: list(dict.fromkeys(x.strip() for x in xs if x.strip()))
            ).explode()
            return outcomes.value_counts().to_dict()
        return {"unknown": len(self.df)}
    
    def _compute_temporal_trends(self) -> Dict[str, Any]:
        """Compute temporal trends."""
        date_col = None
        for col in ["receipt_date", "event_date", "report_date"]:
            if col in self.df.columns:
                date_col = col
                break
        
        if date_col:
            dates = pd.to_datetime(self.df[date_col], errors="coerce")
            monthly = dates.dt.to_period("M").value_counts().sort_index()
            return {
                "monthly_counts": {str(k): int(v) for k, v in monthly.items()},
                "earliest": str(dates.min()),
                "latest": str(dates.max())
            }
        return {"no_date_data": True}
    
    def get_section_data(self, section: str) -> Dict[str, Any]:
        """Get data packet for a specific PADER section."""
        if not self.processed_data:
            self.compute_statistics()
        
        section_mapping = {
            "executive_summary": {
                "total_cases": self.processed_data.get("total_cases"),
                "serious_vs_non_serious": self.processed_data.get("serious_vs_non_serious")
            },
            "demographics": {
                "total_cases": self.processed_data.get("total_cases"),
                "unique_cases": self.processed_data.get("unique_cases"),
                "age_groups": self.processed_data.get("age_groups"),
                "sex_distribution": self.processed_data.get("sex_distribution"),
                "country_distribution": self.processed_data.get("country_distribution")
            },
            "reactions": {
                "common_reactions": self.processed_data.get("common_reactions"),
                "serious_reactions": self.processed_data.get("serious_reactions")
            },
            "outcomes": {
                "outcomes": self.processed_data.get("outcomes")
            },
            "temporal_trends": {
                "temporal_trends": self.processed_data.get("temporal_trends")
            },
            "label_review": {
                "common_reactions": self.processed_data.get("common_reactions"),
                "serious_reactions": self.processed_data.get("serious_reactions")
            },
            "compliance": {
                "serious_vs_non_serious": self.processed_data.get("serious_vs_non_serious"),
                "outcomes": self.processed_data.get("outcomes"),
                "temporal_trends": self.processed_data.get("temporal_trends")
            }
        }
        
        return section_mapping.get(section, {})
