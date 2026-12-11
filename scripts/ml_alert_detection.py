"""Exploratory, period-specific Isolation Forest alerts for Gujarat districts.

These alerts flag unusual multivariate patterns in the selected source data.
They are not infrastructure adequacy judgements or development rankings.
"""

from __future__ import annotations

import argparse
import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd


DISTRICT = "district_name_standardized"
EDUCATION_FEATURES = {
    "Building coverage": "udise_building_2019_20",
    "Functional drinking-water coverage": "udise_functional_drinking_water_2019_20",
    "Functional electricity coverage": "udise_functional_electricity_2019_20",
    "Functional boys' toilet coverage": "udise_functional_boy_toilet_2019_20",
    "Functional girls' toilet coverage": "udise_functional_girl_toilet_2019_20",
    "Handwashing coverage": "udise_handwash_2019_20",
    "Library/reading-corner coverage": "udise_library_or_reading_corner_or_book_bank_2019_20",
}
HEALTHCARE_COMPONENTS = {
    "Sub-centres": ("hdi_sc_rural_2024_25", "hdi_sc_urban_2024_25"),
    "Primary health centres": ("hdi_phc_rural_2024_25", "hdi_phc_urban_2024_25"),
    "Community health centres": ("hdi_chc_rural_2024_25", "hdi_chc_urban_2024_25"),
    "Sub-divisional hospitals": ("hdi_standalone_sdh_2024_25", "hdi_sdh_functioning_as_medical_college_2024_25"),
    "District hospitals": ("hdi_standalone_dh_2024_25", "hdi_dh_functioning_as_medical_college_2024_25"),
}
MIN_DISTRICTS = 10


class AlertModelError(ValueError):
    """Raised when the available district sample cannot support this analysis."""


@dataclass
class PreparedData:
    districts: pd.Series
    raw_features: pd.DataFrame
    values: np.ndarray
    scaler: object
    imputer: object
    feature_names: list[str]
    dropped_features: list[str]
    missing_before_imputation: pd.DataFrame


def education_input(profile: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, str]]:
    """Build same-period 2019–20 school infrastructure coverage indicators."""
    required = [DISTRICT, "udise_total_number_of_schools_2019_20", *EDUCATION_FEATURES.values()]
    absent = [column for column in required if column not in profile]
    if absent:
        raise AlertModelError(f"Education profile is missing required 2019–20 columns: {', '.join(absent)}")
    data = profile[required].copy()
    denominator = pd.to_numeric(data["udise_total_number_of_schools_2019_20"], errors="coerce")
    features = pd.DataFrame(index=data.index)
    for label, source_column in EDUCATION_FEATURES.items():
        numerator = pd.to_numeric(data[source_column], errors="coerce")
        valid = numerator.ge(0) & numerator.le(denominator) & denominator.gt(0)
        features[label] = (numerator.div(denominator).mul(100)).where(valid)
    features.insert(0, DISTRICT, data[DISTRICT])
    return features, {label: "% of reported UDISE+ schools (2019–20)" for label in EDUCATION_FEATURES}


def healthcare_input(profile: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, str]]:
    """Build facility-type totals from the one 2024–25 draft source period."""
    required = [DISTRICT, *(column for pair in HEALTHCARE_COMPONENTS.values() for column in pair)]
    absent = [column for column in required if column not in profile]
    if absent:
        raise AlertModelError(f"Healthcare profile is missing required 2024–25 columns: {', '.join(absent)}")
    data = profile[required].copy()
    features = pd.DataFrame(index=data.index)
    for label, columns in HEALTHCARE_COMPONENTS.items():
        values = data[list(columns)].apply(pd.to_numeric, errors="coerce")
        values = values.mask(values.lt(0))
        features[label] = values.sum(axis=1, min_count=1)
    features.insert(0, DISTRICT, data[DISTRICT])
    return features, {label: "Facilities reported in Health Dynamics 2024–25 draft" for label in HEALTHCARE_COMPONENTS}


def _libraries():
    try:
        from sklearn.ensemble import IsolationForest
        from sklearn.impute import SimpleImputer
        from sklearn.preprocessing import StandardScaler
    except ImportError as exc:  # Keep the rest of the dashboard usable before dependency setup.
        raise AlertModelError(
            "scikit-learn is not installed in this Python environment. Install project requirements with "
            "python -m pip install -r requirements.txt."
        ) from exc
    return IsolationForest, SimpleImputer, StandardScaler


def run_alert_model(
    frame: pd.DataFrame,
    *,
    category: str,
    period: str,
    contamination: float | str = 0.10,
) -> tuple[pd.DataFrame, dict]:
    """Fit a fresh single-sector Isolation Forest and return scores/explanations."""
    if contamination != "auto":
        try:
            contamination = float(contamination)
        except (TypeError, ValueError) as exc:
            raise AlertModelError("Contamination must be 'auto' or a number from 0.01 up to (but not including) 0.5.") from exc
        if not 0.01 <= contamination < 0.5:
            raise AlertModelError("Contamination must be 'auto' or a number from 0.01 up to (but not including) 0.5.")
    if DISTRICT not in frame:
        raise AlertModelError(f"District column '{DISTRICT}' is missing.")
    if frame[DISTRICT].isna().any() or frame[DISTRICT].astype(str).str.strip().eq("").any():
        raise AlertModelError("District names must be present before model fitting.")
    if frame[DISTRICT].duplicated().any():
        raise AlertModelError("Input has duplicate standardized districts; aggregate/resolve duplicates before model fitting.")

    IsolationForest, SimpleImputer, StandardScaler = _libraries()
    feature_columns = [column for column in frame.columns if column != DISTRICT]
    if len(feature_columns) < 2:
        raise AlertModelError("At least two numeric indicators are required for multivariate anomaly detection.")
    numeric = frame[feature_columns].apply(pd.to_numeric, errors="coerce").replace([np.inf, -np.inf], np.nan)
    numeric = numeric.mask(numeric.lt(0))
    original_missing = numeric.isna().sum()
    allowed_missing = max(1, int(np.floor(len(numeric) * 0.25)))
    dropped = [column for column in feature_columns if original_missing[column] > allowed_missing or numeric[column].nunique(dropna=True) < 2]
    numeric = numeric.drop(columns=dropped)
    if numeric.shape[1] < 2:
        raise AlertModelError("Fewer than two usable, non-constant features remain after missing/invalid-value checks.")
    usable_rows = numeric.notna().any(axis=1)
    numeric = numeric.loc[usable_rows].reset_index(drop=True)
    districts = frame.loc[usable_rows, DISTRICT].astype(str).str.strip().reset_index(drop=True)
    missing = numeric.isna()
    if len(numeric) < MIN_DISTRICTS:
        raise AlertModelError(f"Only {len(numeric)} districts have usable data; at least {MIN_DISTRICTS} are required for an exploratory model.")

    imputer = SimpleImputer(strategy="median")
    imputed = imputer.fit_transform(numeric)
    scaler = StandardScaler()
    scaled = scaler.fit_transform(imputed)
    model = IsolationForest(
        n_estimators=300,
        contamination=contamination,
        random_state=42,
        max_samples=min(256, len(numeric)),
    )
    model.fit(scaled)
    decision = model.decision_function(scaled)
    predicted = model.predict(scaled)
    result = pd.DataFrame({
        DISTRICT: districts,
        "category": category,
        "reference_period": period,
        "anomaly_score": -decision,
        "decision_function": decision,
        "alert": np.where(predicted == -1, "Alert", "No Alert"),
        "contamination": str(contamination),
    })
    result = pd.concat([result, numeric.reset_index(drop=True)], axis=1)

    # Isolation Forest has no native feature importance. Describe unusual
    # feature values against their peers using robust median/IQR distances.
    deviations = pd.DataFrame(index=numeric.index)
    descriptions: dict[str, str] = {}
    for column in numeric:
        median = numeric[column].median()
        q25, q75 = numeric[column].quantile([0.25, 0.75])
        spread = q75 - q25
        if not np.isfinite(spread) or spread == 0:
            spread = numeric[column].std(ddof=0)
        if not np.isfinite(spread) or spread == 0:
            spread = 1.0
        deviations[column] = (numeric[column].fillna(median) - median) / spread
        unit = "percentage points" if category == "Education" else "facilities"
        descriptions[column] = f"{column}: {{direction}} the district median by {{delta:.2f}} {unit} ({{distance:.1f}} IQR units)"

    explanations, contributing = [], []
    for index, row in result.iterrows():
        if row["alert"] != "Alert":
            explanations.append("")
            contributing.append("")
            continue
        ranked = deviations.loc[index].abs().sort_values(ascending=False)
        parts = []
        for column in ranked.index[:3]:
            value = numeric.loc[index, column]
            median = numeric[column].median()
            direction = "above" if value >= median else "below"
            parts.append(descriptions[column].format(direction=direction, delta=abs(value - median), distance=abs(deviations.loc[index, column])))
        explanations.append("Unusual feature pattern: " + "; ".join(parts) + ".")
        contributing.append("; ".join(ranked.index[:3]))
    result["unusual_indicators"] = contributing
    result["explanation"] = explanations
    result = result.sort_values("anomaly_score", ascending=False).reset_index(drop=True)

    summary = {
        "category": category,
        "reference_period": period,
        "districts_analysed": int(len(result)),
        "alerts": int(result["alert"].eq("Alert").sum()),
        "no_alert": int(result["alert"].eq("No Alert").sum()),
        "contamination": str(contamination),
        "features_used": list(numeric.columns),
        "features_dropped": dropped,
        "missing_cells_imputed": int(missing.sum().sum()),
        "score_min": float(result["anomaly_score"].min()),
        "score_median": float(result["anomaly_score"].median()),
        "score_max": float(result["anomaly_score"].max()),
    }
    return result, summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Fit and report period-specific Gujarat district infrastructure alerts.")
    parser.add_argument("--contamination", default="0.10", help="Expected anomaly fraction from 0.01 to <0.50, or 'auto'.")
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    processed = root / "data" / "processed"
    output = root / "reports" / "ml_alerts"
    output.mkdir(parents=True, exist_ok=True)
    specs = [
        ("education", "Education", "UDISE+ 2019–20", "education_cleaned.csv", education_input),
        ("healthcare", "Healthcare", "Health Dynamics 2024–25 draft", "healthcare_cleaned.csv", healthcare_input),
    ]
    for slug, category, period, filename, builder in specs:
        profile = pd.read_csv(processed / filename, low_memory=False)
        model_input, _ = builder(profile)
        results, summary = run_alert_model(model_input, category=category, period=period, contamination=args.contamination)
        results.to_csv(output / f"{slug}_district_alerts.csv", index=False, encoding="utf-8-sig")
        (output / f"{slug}_model_summary.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
        print(f"{category}: {summary['districts_analysed']} districts; {summary['alerts']} alerts; {summary['no_alert']} no-alert; features={len(summary['features_used'])}; contamination={summary['contamination']}")


if __name__ == "__main__":
    main()

