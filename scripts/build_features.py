"""Create interpretable, traceable features without a composite score."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
PROCESSED = ROOT / "data" / "processed"
CURRENT_DISTRICT_COUNT = 34


def add_feature(
    records: list[dict[str, str]],
    *,
    name: str,
    description: str,
    source: str,
    formula: str,
    units: str,
    period: str,
    limitations: str,
) -> None:
    records.append({
        "feature_name": name,
        "description": description,
        "source_indicator": source,
        "formula": formula,
        "units": units,
        "reference_period": period,
        "missing_value_handling": "No imputation; undefined or zero-denominator features are left missing.",
        "limitations": limitations,
    })


def main() -> None:
    education = pd.read_csv(PROCESSED / "education_cleaned.csv")
    healthcare = pd.read_csv(PROCESSED / "healthcare_cleaned.csv")
    keys = ["district_code", "district_name_standardized"]
    education_columns = [
        "government_school_reference_year", "enrolment_academic_year",
        "total_government_schools", "schools_with_smart_classrooms",
        "schools_with_functional_smart_classrooms", "total_boys_enrolled_2019_20",
        "total_girls_enrolled_2019_20", "total_enrolment_2019_20",
        "udise_infrastructure_reference_year", "udise_total_number_of_schools_2019_20",
        "udise_building_2019_20", "udise_functional_drinking_water_2019_20",
        "udise_functional_electricity_2019_20", "udise_functional_boy_toilet_2019_20",
        "udise_functional_girl_toilet_2019_20", "udise_functional_toilet_facility_2019_20",
        "udise_handwash_2019_20", "udise_library_or_reading_corner_or_book_bank_2019_20",
    ]
    hdi_count_columns = [
        "hdi_sc_rural_2024_25", "hdi_sc_urban_2024_25", "hdi_phc_rural_2024_25",
        "hdi_phc_urban_2024_25", "hdi_chc_rural_2024_25", "hdi_chc_urban_2024_25",
        "hdi_standalone_sdh_2024_25", "hdi_standalone_dh_2024_25",
        "hdi_dh_functioning_as_medical_college_2024_25",
        "hdi_sdh_functioning_as_medical_college_2024_25",
        "hdi_standalone_medical_college_2024_25",
    ]
    health_columns = [
            "rhs_reference_date", "aam_reference_date", "rhs_sub_centres",
            "rhs_primary_health_centres", "rhs_community_health_centres",
            "rhs_sub_divisional_hospitals", "rhs_district_hospitals",
            "rhs_public_health_facilities_total", "aam_operational_aam_count",
            "hdi_reference_date", "hdi_report_status", *hdi_count_columns,
    ]
    features = education[keys + education_columns].merge(
        healthcare[["district_name_standardized", *health_columns]],
        on="district_name_standardized",
        how="left",
        validate="one_to_one",
    )
    if (len(features) != CURRENT_DISTRICT_COUNT
            or features["district_name_standardized"].isna().any()
            or features["district_name_standardized"].duplicated().any()):
        raise ValueError(f"Expected one feature row for each of Gujarat's {CURRENT_DISTRICT_COUNT} current districts")

    features["schools_with_smart_classrooms"] = pd.to_numeric(features["schools_with_smart_classrooms"], errors="coerce")
    features["schools_with_functional_smart_classrooms"] = pd.to_numeric(features["schools_with_functional_smart_classrooms"], errors="coerce")
    school_total = pd.to_numeric(features["total_government_schools"], errors="coerce")
    smart = features["schools_with_smart_classrooms"]
    functional = features["schools_with_functional_smart_classrooms"]
    school_valid = school_total.notna() & smart.notna() & functional.notna()
    if ((school_total[school_valid] <= 0).any()
            or (functional[school_valid] > smart[school_valid]).any()
            or (smart[school_valid] > school_total[school_valid]).any()):
        raise ValueError("School smart-classroom counts violate denominator or subset constraints")

    features["smart_classroom_coverage_pct"] = 100 * smart / school_total
    features["functional_smart_classroom_coverage_pct"] = 100 * functional / school_total
    features["nonfunctional_smart_classroom_share_pct"] = 100 * (smart - functional) / school_total
    features["functional_among_smart_classrooms_pct"] = (100 * functional / smart).where(smart > 0)

    boys = pd.to_numeric(features["total_boys_enrolled_2019_20"], errors="coerce")
    girls = pd.to_numeric(features["total_girls_enrolled_2019_20"], errors="coerce")
    total_enrolment = pd.to_numeric(features["total_enrolment_2019_20"], errors="coerce")
    features["girls_share_of_enrolment_pct"] = (100 * girls / total_enrolment).where(total_enrolment > 0)
    features["girls_to_boys_enrolment_ratio"] = (girls / boys).where(boys > 0)

    udise_total = pd.to_numeric(features["udise_total_number_of_schools_2019_20"], errors="coerce")
    udise_counts = {
        "building": "udise_building_2019_20",
        "functional_drinking_water": "udise_functional_drinking_water_2019_20",
        "functional_electricity": "udise_functional_electricity_2019_20",
        "functional_boy_toilet": "udise_functional_boy_toilet_2019_20",
        "functional_girl_toilet": "udise_functional_girl_toilet_2019_20",
        "functional_toilet_facility": "udise_functional_toilet_facility_2019_20",
        "handwash": "udise_handwash_2019_20",
        "library_or_reading_corner_or_book_bank": "udise_library_or_reading_corner_or_book_bank_2019_20",
    }
    udise_valid = udise_total.notna()
    if (udise_total[udise_valid] <= 0).any():
        raise ValueError("UDISE+ 2019-20 school totals are non-positive")
    for indicator, column in udise_counts.items():
        values = pd.to_numeric(features[column], errors="coerce")
        valid = values.notna() & udise_total.notna()
        if (values[valid] < 0).any() or (values[valid] > udise_total[valid]).any():
            raise ValueError(f"UDISE+ facility count is invalid for {indicator}")
        features[f"udise_{indicator}_coverage_pct"] = 100 * values / udise_total

    component_map = {
        "sub_centres": "rhs_sub_centres",
        "primary_health_centres": "rhs_primary_health_centres",
        "community_health_centres": "rhs_community_health_centres",
        "sub_divisional_hospitals": "rhs_sub_divisional_hospitals",
        "district_hospitals": "rhs_district_hospitals",
    }
    rhs_total = pd.to_numeric(features["rhs_public_health_facilities_total"], errors="coerce")
    component_sum = sum(pd.to_numeric(features[column], errors="coerce") for column in component_map.values())
    rhs_valid = rhs_total.notna() & component_sum.notna()
    if not np.isclose(rhs_total[rhs_valid].to_numpy(), component_sum[rhs_valid].to_numpy()).all():
        raise ValueError("Rural Health Statistics total does not equal the sum of reported facility types")
    for short_name, column in component_map.items():
        features[f"{short_name}_share_of_rhs_facilities_pct"] = (
            100 * pd.to_numeric(features[column], errors="coerce") / rhs_total
        ).where(rhs_total > 0)

    log_sources = {
        "total_government_schools": school_total,
        "total_enrolment_2019_20": total_enrolment,
        "rhs_public_health_facilities_total": rhs_total,
        "aam_operational_aam_count": pd.to_numeric(features["aam_operational_aam_count"], errors="coerce"),
    }
    for source_name, values in log_sources.items():
        logged = np.log1p(values.where(values >= 0))
        log_name = f"log1p_{source_name}"
        features[log_name] = logged
        std = float(logged.std(ddof=0))
        z_name = f"z_{log_name}"
        features[z_name] = (logged - logged.mean()) / std if std > 0 else np.nan

    scale_sources = {
        "smart_classroom_coverage_pct": features["smart_classroom_coverage_pct"],
        "functional_smart_classroom_coverage_pct": features["functional_smart_classroom_coverage_pct"],
        "girls_share_of_enrolment_pct": features["girls_share_of_enrolment_pct"],
    }
    for source_name, values in scale_sources.items():
        std = float(values.std(ddof=0))
        features[f"z_{source_name}"] = (values - values.mean()) / std if std > 0 else np.nan

    dictionary: list[dict[str, str]] = []
    common_limit = "District-level descriptive feature; it is not a measure of adequacy and is not combined into a score."
    add_feature(dictionary, name="smart_classroom_coverage_pct", description="Share of government schools reported with smart classrooms.", source="schools_with_smart_classrooms; total_government_schools", formula="100 × schools_with_smart_classrooms / total_government_schools", units="Percent of government schools", period="2021-22", limitations=common_limit)
    add_feature(dictionary, name="functional_smart_classroom_coverage_pct", description="Share of government schools reported with functional smart classrooms.", source="schools_with_functional_smart_classrooms; total_government_schools", formula="100 × schools_with_functional_smart_classrooms / total_government_schools", units="Percent of government schools", period="2021-22", limitations=common_limit)
    add_feature(dictionary, name="nonfunctional_smart_classroom_share_pct", description="Share of government schools counted with a smart classroom that was not reported functional.", source="schools_with_smart_classrooms; schools_with_functional_smart_classrooms; total_government_schools", formula="100 × (smart classroom schools − functional smart classroom schools) / total government schools", units="Percent of government schools", period="2021-22", limitations="Depends on the source's definition and reporting of functional smart classrooms; not a direct measure of use or quality.")
    add_feature(dictionary, name="functional_among_smart_classrooms_pct", description="Share of reported smart-classroom schools whose classroom was reported functional.", source="schools_with_functional_smart_classrooms; schools_with_smart_classrooms", formula="100 × functional smart classroom schools / smart classroom schools", units="Percent of smart-classroom schools", period="2021-22", limitations="Undefined when the reported smart-classroom count is zero; no imputation.")
    add_feature(dictionary, name="girls_share_of_enrolment_pct", description="Girls' share of all reported student enrolment across classes and school groups.", source="total_girls_enrolled_2019_20; total_enrolment_2019_20", formula="100 × girls enrolled / total enrolment", units="Percent of enrolment", period="2019-20", limitations="UDISE+ aggregate; not adjusted for the district's school-age population or out-of-school children.")
    add_feature(dictionary, name="girls_to_boys_enrolment_ratio", description="Reported girls' enrolment divided by boys' enrolment.", source="total_girls_enrolled_2019_20; total_boys_enrolled_2019_20", formula="girls enrolled / boys enrolled", units="Ratio", period="2019-20", limitations="An enrolment ratio, not a population-based gender parity measure.")
    for indicator, column in udise_counts.items():
        add_feature(dictionary, name=f"udise_{indicator}_coverage_pct", description=f"Share of all UDISE+ schools reporting {indicator.replace('_', ' ')}.", source=f"{column}; udise_total_number_of_schools_2019_20", formula=f"100 × {column} / udise_total_number_of_schools_2019_20", units="Percent of reported schools", period="2019-20", limitations="Derived from complete-coverage UDISE+ district aggregates; describes reported school facilities, not adequacy or quality.")
    for short_name, column in component_map.items():
        add_feature(dictionary, name=f"{short_name}_share_of_rhs_facilities_pct", description=f"{short_name.replace('_', ' ')} share of the district's reported rural public health facility total.", source=f"{column}; rhs_public_health_facilities_total", formula=f"100 × {column} / rhs_public_health_facilities_total", units="Percent of reported RHS facilities", period="2020-03-31", limitations="Describes facility mix, not staffing, beds, service quality, or population access.")
    hdi_source_names = {
        "hdi_sc_rural_2024_25": "Functional rural sub-centres",
        "hdi_sc_urban_2024_25": "Functional urban sub-centres",
        "hdi_phc_rural_2024_25": "Functional rural primary health centres",
        "hdi_phc_urban_2024_25": "Functional urban primary health centres",
        "hdi_chc_rural_2024_25": "Functional rural community health centres",
        "hdi_chc_urban_2024_25": "Functional urban community health centres",
        "hdi_standalone_sdh_2024_25": "Standalone sub-divisional hospitals",
        "hdi_standalone_dh_2024_25": "Standalone district hospitals",
        "hdi_dh_functioning_as_medical_college_2024_25": "District hospitals functioning as medical colleges",
        "hdi_sdh_functioning_as_medical_college_2024_25": "Sub-divisional hospitals functioning as medical colleges",
        "hdi_standalone_medical_college_2024_25": "Standalone medical colleges",
    }
    for column, description in hdi_source_names.items():
        add_feature(
            dictionary,
            name=column,
            description=f"{description} reported in the 2024-25 draft Health Dynamics table.",
            source=column,
            formula="Source-reported count; no transformation",
            units="Facilities",
            period="2024-25 (as of 2025-03-31; draft)",
            limitations="Ministry report is labeled draft and uses 33 pre-split districts; Banaskantha is left unmatched and no current-boundary allocation is made.",
        )
    for source_name, period in [
        ("total_government_schools", "2021-22"),
        ("total_enrolment_2019_20", "2019-20"),
        ("rhs_public_health_facilities_total", "2020-03-31"),
        ("aam_operational_aam_count", "2024-08-12"),
    ]:
        log_name = f"log1p_{source_name}"
        z_name = f"z_{log_name}"
        add_feature(dictionary, name=log_name, description=f"Natural-log transform of 1 plus {source_name.replace('_', ' ')}.", source=source_name, formula=f"ln(1 + {source_name})", units="Log-transformed count", period=period, limitations="Reduces right skew but does not adjust for population or district area.")
        add_feature(dictionary, name=z_name, description=f"Standardized log feature for {source_name.replace('_', ' ')}.", source=log_name, formula=f"({log_name} − mean across available districts) / population standard deviation across available districts", units="Standard deviations from the available-district mean", period=period, limitations="Relative to available matched districts in this Gujarat input; unavailable source values remain missing. It is not a score or measure of adequacy.")
    for source_name in scale_sources:
        z_name = f"z_{source_name}"
        add_feature(dictionary, name=z_name, description=f"Standardized {source_name.replace('_', ' ')} feature.", source=source_name, formula=f"({source_name} − mean across available districts) / population standard deviation across available districts", units="Standard deviations from the available-district mean", period="2021-22" if source_name.startswith("smart") or source_name.startswith("functional") else "2019-20", limitations="Relative to available matched districts in this Gujarat input; unavailable source values remain missing. It is not a score or measure of adequacy.")

    features = features.sort_values("district_name_standardized").reset_index(drop=True)
    features.to_csv(PROCESSED / "district_features.csv", index=False)
    pd.DataFrame(dictionary).to_csv(PROCESSED / "feature_dictionary.csv", index=False)
    print(f"Created {len(features)} district feature rows and {len(dictionary)} documented features.")
    print(f"Values unavailable for historical split districts remain missing; feature rows: {len(features)}.")
    print("No composite infrastructure score or population-adjusted rates were created.")


if __name__ == "__main__":
    main()
