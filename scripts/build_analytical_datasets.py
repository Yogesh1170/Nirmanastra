"""Build defensible district-level education and healthcare analysis tables.

Raw data and source-specific cleaned copies are preserved. This script only
aggregates dimensions documented as partitions in UDISE+ and records the
coverage and exclusions applied to each derived table.
"""

from __future__ import annotations

import re
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"

DISTRICT_KEY = "district_name_standardized"
EXCLUDED_CONNECTIVITY_COLUMNS = {"schools_with_internet", "internet"}
CURRENT_DISTRICT_COUNT = 34
LEGACY_DISTRICT_COUNT = 33
ENROLMENT_METRICS = [
    "pre_primary_boy", "pre_primary_girl",
    *[f"class{grade}_{sex}" for sex in ("boy", "girl") for grade in range(1, 13)],
]


def read_processed(name: str) -> pd.DataFrame:
    path = PROCESSED / name
    if not path.exists():
        raise FileNotFoundError(f"Run scripts/validate_datasets.py first; missing {path.relative_to(ROOT)}")
    return pd.read_csv(path)


def source_name_to_snake(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.strip().casefold()).strip("_") or "unnamed_column"


def require_current_districts(frame: pd.DataFrame, dataset: str) -> None:
    if frame[DISTRICT_KEY].isna().any() or frame[DISTRICT_KEY].duplicated().any():
        raise ValueError(f"{dataset} must have one unambiguous row for each standardized district")
    if len(frame) != CURRENT_DISTRICT_COUNT:
        raise ValueError(f"{dataset} has {len(frame)} rows; expected {CURRENT_DISTRICT_COUNT} current Gujarat districts")


def build_udise_enrolment(master: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    data = read_processed("udise_plus_gujarat_enrolment_2015-16_to_2019-20_cleaned.csv")
    data["ac_year"] = data["ac_year"].astype(str)
    metrics = [column for column in ENROLMENT_METRICS if column in data.columns]
    for column in metrics:
        data[column] = pd.to_numeric(data[column], errors="coerce")

    coverage_rows = []
    for year, part in data.groupby("ac_year", dropna=False):
        complete_metric_rows = part[metrics].notna().any(axis=1)
        matched_rows = part.loc[complete_metric_rows].dropna(subset=[DISTRICT_KEY])
        coverage_rows.append({
            "academic_year": year,
            "source_rows": int(len(part)),
            "source_districts_with_rows": int(part["district_name_raw"].nunique()),
            "districts_with_rows": int(matched_rows[DISTRICT_KEY].nunique()),
            "rows_with_any_enrolment_measure": int(complete_metric_rows.sum()),
            "rows_with_all_enrolment_measures_missing": int((~complete_metric_rows).sum()),
            "usable_for_statewide_district_comparison": bool(
                matched_rows[DISTRICT_KEY].nunique() == len(master)
                and complete_metric_rows.any()
            ),
        })
    coverage = pd.DataFrame(coverage_rows).sort_values("academic_year")

    # 2019-20 has complete source measures in all 33 pre-split district records.
    usable = data.loc[data["ac_year"].eq("2019-20")].copy()
    usable = usable.loc[usable[metrics].notna().any(axis=1)]
    usable = usable.dropna(subset=[DISTRICT_KEY])
    if usable[metrics].isna().any().any():
        raise ValueError("2019-20 UDISE+ enrolment contains partial missing measures; do not sum it silently")
    if usable[DISTRICT_KEY].nunique() != LEGACY_DISTRICT_COUNT - 1:
        raise ValueError("Expected 32 directly matchable 2019-20 UDISE+ districts after excluding split Banaskantha")

    # The source rows partition enrolment by location, management, school
    # category, and social category. Exact repeated rows with no measures were
    # already excluded above; no reported enrolment row is deduplicated.
    totals = usable.groupby(DISTRICT_KEY, as_index=False)[metrics].sum(min_count=1)
    boy_columns = [column for column in metrics if column.endswith("_boy")]
    girl_columns = [column for column in metrics if column.endswith("_girl")]
    totals["total_boys_enrolled_2019_20"] = totals[boy_columns].sum(axis=1, min_count=1)
    totals["total_girls_enrolled_2019_20"] = totals[girl_columns].sum(axis=1, min_count=1)
    totals["total_enrolment_2019_20"] = totals["total_boys_enrolled_2019_20"] + totals["total_girls_enrolled_2019_20"]
    totals["enrolment_academic_year"] = "2019-20"
    totals["enrolment_source_rows_aggregated"] = usable.groupby(DISTRICT_KEY).size().reindex(totals[DISTRICT_KEY]).to_numpy()
    totals = master[["district_code", DISTRICT_KEY]].merge(
        totals, on=DISTRICT_KEY, how="left", validate="one_to_one"
    )
    require_current_districts(totals, "UDISE+ enrolment district table")
    return totals, coverage


def build_udise_infrastructure() -> tuple[pd.DataFrame, pd.DataFrame]:
    data = read_processed("udise_plus_gujarat_school_infrastructure_2012-13_to_2019-20_cleaned.csv")
    data["academic_year"] = data["academic_year"].astype(str)
    metadata = {
        "academic_year", "state_code", "state_name", "district_code", "district_name_raw",
        DISTRICT_KEY, "district_match_key", "district_match_status", "block_code",
        "udise_block_name", "school_category_id", "school_category_name",
        "school_management_id", "school_management_name", "location", "school_type_id", "school_type",
    }
    measure_columns = [
        column for column in data.columns
        if column not in metadata
        and not any(term in column.casefold() for term in EXCLUDED_CONNECTIVITY_COLUMNS)
        and pd.api.types.is_numeric_dtype(data[column])
    ]
    if "total_number_of_schools" not in measure_columns:
        raise ValueError("UDISE+ infrastructure total-school measure not found")

    coverage_rows = []
    for year, part in data.groupby("academic_year"):
        coverage_rows.append({
            "academic_year": year,
            "source_rows": int(len(part)),
            "source_districts_with_rows": int(part["district_name_raw"].nunique()),
            "districts_with_rows": int(part[DISTRICT_KEY].nunique()),
            "rows_with_missing_school_type": int(part["school_type"].isna().sum()),
            "complete_legacy_district_coverage": bool(
                part["district_name_raw"].nunique() == LEGACY_DISTRICT_COUNT
            ),
            "usable_for_statewide_district_comparison": bool(
                part[DISTRICT_KEY].nunique() == CURRENT_DISTRICT_COUNT
            ),
        })
    by_year = pd.DataFrame(coverage_rows)

    # Aggregate only years with all 33 districts. Counts are additive over the
    # mutually exclusive source dimensions in this UDISE+ resource.
    full_years = set(by_year.loc[by_year["complete_legacy_district_coverage"], "academic_year"])
    complete = data.loc[data["academic_year"].isin(full_years)].copy()
    annual = complete.groupby(["academic_year", DISTRICT_KEY], as_index=False)[measure_columns].sum(min_count=1)
    annual = annual.sort_values(["academic_year", DISTRICT_KEY]).reset_index(drop=True)
    annual["aggregation_note"] = (
        "Summed school counts across block, location, management, school category, and school type; "
        "connectivity measures excluded. Source years cover 33 pre-split districts; the Banaskantha row "
        "is omitted because its current boundary split cannot be allocated."
    )
    return annual, by_year.sort_values("academic_year")


def build_education(
    master: pd.DataFrame,
    enrolment: pd.DataFrame,
    udise_infrastructure: pd.DataFrame,
) -> pd.DataFrame:
    schools = read_processed("gujarat_district_government_schools_2021-22_cleaned.csv")
    schools = schools.drop(columns=[column for column in EXCLUDED_CONNECTIVITY_COLUMNS if column in schools.columns])
    school_keep = [DISTRICT_KEY, "total_government_schools", "schools_with_smart_classrooms",
                   "schools_with_functional_smart_classrooms", "reference_year"]
    schools = schools[[column for column in school_keep if column in schools.columns]].rename(
        columns={"reference_year": "government_school_reference_year"}
    )

    enrollment_keep = [DISTRICT_KEY, "total_boys_enrolled_2019_20", "total_girls_enrolled_2019_20",
                       "total_enrolment_2019_20", "enrolment_academic_year"]
    infra = udise_infrastructure.loc[udise_infrastructure["academic_year"].eq("2019-20")].copy()
    infra_metrics = [
        column for column in infra.columns
        if column not in {"academic_year", DISTRICT_KEY, "aggregation_note"}
    ]
    infra = infra[["academic_year", DISTRICT_KEY, *infra_metrics]].rename(columns={
        "academic_year": "udise_infrastructure_reference_year",
        **{column: f"udise_{column}_2019_20" for column in infra_metrics},
    })
    education = master[["district_code", DISTRICT_KEY]].merge(
        schools, on=DISTRICT_KEY, how="left", validate="one_to_one"
    )
    education = education.merge(enrolment[enrollment_keep], on=DISTRICT_KEY, how="left", validate="one_to_one")
    education = education.merge(infra, on=DISTRICT_KEY, how="left", validate="one_to_one")
    require_current_districts(education, "Education profile")
    return education.sort_values(DISTRICT_KEY).reset_index(drop=True)


def build_healthcare(master: pd.DataFrame) -> tuple[pd.DataFrame, int]:
    rhs = read_processed("gujarat_district_public_health_facilities_2020-03-31_cleaned.csv")
    rhs_cols = [DISTRICT_KEY, "sub_centres", "primary_health_centres", "community_health_centres",
                "sub_divisional_hospitals", "district_hospitals", "public_health_facilities_total", "reference_date"]
    rhs = rhs[[column for column in rhs_cols if column in rhs.columns]].rename(
        columns={column: f"rhs_{column}" for column in rhs_cols if column != DISTRICT_KEY}
    )

    hdi = read_processed("health_dynamics_gujarat_district_facilities_2024-25_draft_cleaned.csv")
    hdi_cols = [
        DISTRICT_KEY, "sc_rural", "sc_urban", "phc_rural", "phc_urban", "chc_rural", "chc_urban",
        "standalone_sdh", "standalone_dh", "dh_functioning_as_medical_college",
        "sdh_functioning_as_medical_college", "standalone_medical_college", "reference_date", "report_status",
    ]
    hdi = hdi[[column for column in hdi_cols if column in hdi.columns]].rename(columns={
        "reference_date": "hdi_reference_date",
        "report_status": "hdi_report_status",
        **{column: f"hdi_{column}_2024_25" for column in hdi_cols if column not in {DISTRICT_KEY, "reference_date", "report_status"}},
    })

    aam = read_processed("aam_gujarat_district_counts_2024-08-12_cleaned.csv")
    aam_cols = [DISTRICT_KEY, "operational_aam_count", "named_facility_count", "reference_date"]
    aam = aam[[column for column in aam_cols if column in aam.columns]].rename(
        columns={column: f"aam_{column}" for column in aam_cols if column != DISTRICT_KEY}
    )

    nfhs = read_processed("nfhs5_gujarat_district_factsheet_2019-2021_cleaned.csv")
    invalid_report_path = REPORTS / "invalid_value_report.csv"
    invalid_report = pd.read_csv(invalid_report_path)
    invalid_pct = invalid_report.loc[
        invalid_report["dataset"].eq("nfhs5_gujarat_district_factsheet_2019-2021.csv")
        & invalid_report["issue_type"].eq("percentage_outside_0_100")
    ].copy()
    original_columns = list(pd.read_csv(RAW / "nfhs5_gujarat_district_factsheet_2019-2021.csv", nrows=0).columns)
    normalized_names: dict[str, str] = {}
    seen: dict[str, int] = {}
    for original in original_columns:
        base = source_name_to_snake(original)
        seen[base] = seen.get(base, 0) + 1
        normalized_names[original] = base if seen[base] == 1 else f"{base}_{seen[base]}"

    invalid_counts = pd.Series(dtype="int64")
    if not invalid_pct.empty:
        invalid_pct["row_index"] = pd.to_numeric(invalid_pct["source_row_number"], errors="coerce").astype(int) - 2
        invalid_pct["clean_column"] = invalid_pct["column"].map(normalized_names)
        invalid_counts = invalid_pct.groupby("row_index").size()
        for _, issue in invalid_pct.iterrows():
            column = issue["clean_column"]
            row = int(issue["row_index"])
            if column in nfhs.columns and 0 <= row < len(nfhs):
                nfhs.loc[row, column] = np.nan

    district_name_col = normalized_names.get("District Names", "district_names")
    if district_name_col in nfhs.columns:
        invalid_pct["district_key"] = invalid_pct["row_index"].map(
            nfhs[DISTRICT_KEY].to_dict()
        ) if not invalid_pct.empty else pd.Series(dtype=str)
        invalid_by_district = invalid_pct.groupby("district_key").size() if not invalid_pct.empty else pd.Series(dtype=int)
    else:
        invalid_by_district = pd.Series(dtype=int)

    nfhs_cols = [column for column in nfhs.columns if column not in {
        "state_ut", "district_name_raw", "district_match_key", "district_match_status", DISTRICT_KEY
    }]
    nfhs = nfhs[[DISTRICT_KEY, *nfhs_cols]].rename(columns={column: f"nfhs5_{column}" for column in nfhs_cols})
    nfhs["nfhs5_invalid_percentage_cells_set_missing"] = nfhs[DISTRICT_KEY].map(invalid_by_district).fillna(0).astype(int)

    healthcare = master[["district_code", DISTRICT_KEY]].merge(
        rhs, on=DISTRICT_KEY, how="left", validate="one_to_one"
    )
    healthcare = healthcare.merge(hdi, on=DISTRICT_KEY, how="left", validate="one_to_one")
    healthcare = healthcare.merge(aam, on=DISTRICT_KEY, how="left", validate="one_to_one")
    healthcare = healthcare.merge(nfhs, on=DISTRICT_KEY, how="left", validate="one_to_one")
    require_current_districts(healthcare, "Healthcare profile")
    return healthcare.sort_values(DISTRICT_KEY).reset_index(drop=True), int(len(invalid_pct))


def write_data_gaps() -> None:
    rows = [
        {
            "topic": "Hospital beds and healthcare personnel",
            "status": "Not included in district comparisons",
            "reason": "The latest collected Health Dynamics district table reports facility counts, while bed and workforce tables available in the report are not district-level Gujarat series.",
            "source_url": "https://www.mohfw-dohfw.gov.in/static/uploads/2026/10/ad371537b4765ba9d19b44c338e099d6.pdf",
            "implication": "Do not distribute state totals across districts or infer local capacity.",
        },
        {
            "topic": "Recent district-level school infrastructure",
            "status": "Not available in the collected files",
            "reason": "The verified 2024-25 UDISE+ infrastructure summary is state-wise. The collected district/block detail ends in 2019-20, with separate government-school indicators for 2021-22.",
            "source_url": "https://dsel.education.gov.in/sites/default/files/statistics/report_in_PDF/ext2425.pdf",
            "implication": "Use each indicator with its stated year; do not present 2019-20 school facility counts as current.",
        },
        {
            "topic": "Current-district population denominator",
            "status": "Unavailable for all 34 districts in a compatible geography",
            "reason": "The collected Census 2011 table covers 26 historical districts; 10 have split-boundary relationships, and the later Banaskantha split adds a current district without a compatible district-level denominator.",
            "source_url": "https://censusindia.gov.in/nada/index.php/catalog/42526/download/46152/A-1_NO_OF_VILLAGES_TOWNS_HOUSEHOLDS_POPULATION_AND_AREA.xlsx",
            "implication": "Population-adjusted facility rates are omitted rather than computed with a mismatched denominator.",
        },
        {
            "topic": "UDISE+ enrolment before 2019-20",
            "status": "Incomplete district coverage",
            "reason": "Earlier academic years have reported measures for only 2 to 3 districts. The 2019-20 file covers 33 pre-split districts; 32 map directly to the current 34-district geography.",
            "source_url": "https://www.data.gov.in/catalog/enrolment-location-school-management-school-category-and-social-category-udise-plus",
            "implication": "2019-20 values are retained for 32 directly matched current districts. The old Banaskantha total is not assigned to either side of the split.",
        },
        {
            "topic": "Pre-split Banaskantha records",
            "status": "Not assigned to current Banaskantha or Vav-Tharad",
            "reason": "The 34th district, Vav-Tharad, was created from Banaskantha effective 2025-10-02. Collected education, AAM, NFHS-5, RHS, and UDISE+ extracts predate that boundary change and do not identify facilities or observations on each side.",
            "source_url": "https://vavtharad.nic.in/about-district/history/",
            "implication": "Both current districts remain missing for those legacy measures; no split or proportional allocation is made.",
        },
        {
            "topic": "Current district boundary polygons for the map",
            "status": "32 current boundaries match; split area is unassigned",
            "reason": "The locally stored ArcGIS-hosted layer was last edited 2025-12-10 and contains 33 Gujarat polygons. Its Banas Kantha polygon predates the split and there is no separate Vav-Tharad polygon.",
            "source_url": "https://services7.arcgis.com/KyVYEOdteN9vDcGi/ArcGIS/rest/services/Gujarat_WFL1/FeatureServer/1",
            "implication": "The dashboard displays 32 matched current districts and a neutral historical Banas Kantha shape; the map is contextual, not a complete current-boundary map.",
        },
        {
            "topic": "NFHS-6 Gujarat district fact sheets",
            "status": "Official release located; district compendium not collected",
            "reason": "IIPS lists released district fact-sheet compendiums, but its guest download form requires name, mobile number, email, profession, and purpose. No personal details were supplied or entered.",
            "source_url": "https://www.nfhsiips.in/nfhsuser/whatsnew.php",
            "implication": "NFHS-5 remains the latest collected district survey file; use the existing indicators with the 2019-21 survey period.",
        },
    ]
    pd.DataFrame(rows).to_csv(REPORTS / "data_gaps.csv", index=False)


def main() -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    master = read_processed("district_master.csv")[["district_code", DISTRICT_KEY]].copy()
    master["district_code"] = master["district_code"].astype("string")
    require_current_districts(master, "Current district master")

    enrolment, enrolment_coverage = build_udise_enrolment(master)
    infrastructure, infrastructure_coverage = build_udise_infrastructure()
    education = build_education(master, enrolment, infrastructure)
    healthcare, invalid_nfhs_cells = build_healthcare(master)

    enrolment.to_csv(PROCESSED / "udise_enrolment_district_2019-20.csv", index=False)
    enrolment_coverage.to_csv(PROCESSED / "udise_enrolment_year_coverage.csv", index=False)
    infrastructure.to_csv(PROCESSED / "udise_infrastructure_district_year.csv", index=False)
    infrastructure_coverage.to_csv(PROCESSED / "udise_infrastructure_year_coverage.csv", index=False)
    education.to_csv(PROCESSED / "education_cleaned.csv", index=False)
    healthcare.to_csv(PROCESSED / "healthcare_cleaned.csv", index=False)
    write_data_gaps()

    print(f"Education profile: {len(education)} districts")
    print(f"Healthcare profile: {len(healthcare)} districts")
    print(f"UDISE enrolment 2019-20: {enrolment['total_enrolment_2019_20'].notna().sum()} directly matched current districts out of {len(enrolment)}")
    print(f"UDISE infrastructure complete legacy-coverage district-years: {len(infrastructure)} rows")
    print(f"NFHS invalid percentage cells set missing in analysis copy: {invalid_nfhs_cells}")


if __name__ == "__main__":
    main()
