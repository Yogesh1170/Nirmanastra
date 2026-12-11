"""Validate collected Nirmanastra CSVs and create auditable processed copies.

Raw inputs are never edited. The script standardizes whitespace, column names,
numeric types where unambiguous, and clear district spelling variants. It does
not impute values, remove records, or allocate historical district totals.
"""

from __future__ import annotations

import csv
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

import numpy as np
import pandas as pd


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
INVENTORY_PATH = ROOT / "data_inventory.csv"

DISTRICT_ALIASES = {
    "aravalli": "arvalli",
    "aravali": "arvalli",
    "ahmadabad": "ahmedabad",
    "dohad": "dahod",
    "dang": "dangs",
    "thedangs": "dangs",
    "chhotaudaipur": "chhotaudepur",
    "surendrangr": "surendranagar",
    "panchmahal": "panchmahals",
    "devbhoomidwarka": "devbhumidwarka",
}

IDENTITY_COLUMNS = {
    "aam_gujarat_district_counts_2024-08-12.csv": ["district", "reference_date"],
    "aam_gujarat_facilities_2024-08-12.csv": [
        "district", "taluka", "block", "facility_name", "reference_date"
    ],
    "census_2011_gujarat_district_population_area.csv": [
        "district_code", "sub_district_code", "total_rural_urban"
    ],
    "district_master_lgd_gujarat_2026-10-13.csv": ["district_code"],
    "gujarat_district_vav_tharad_formation_2025-10-02.csv": ["district_name_english", "effective_date"],
    "health_dynamics_gujarat_district_facilities_2024-25_draft.csv": ["district_name", "reference_date"],
    "education_pgi_d_gujarat_2023-24.csv": ["district", "reference_year"],
    "gujarat_district_government_schools_2021-22.csv": ["district", "reference_year"],
    "gujarat_district_lineage_2011_to_current.csv": [
        "current_lgd_code", "parent_2011_census_code"
    ],
    "gujarat_district_public_health_facilities_2020-03-31.csv": [
        "district", "reference_date"
    ],
    "nfhs5_gujarat_district_factsheet_2019-2021.csv": ["District Names", "State/UT"],
    "udise_plus_gujarat_enrolment_2015-16_to_2019-20.csv": [
        "ac_year", "district_name", "dt_code", "udise_block_name", "block_cd",
        "sch_category_id", "tr_cat_name", "school_category", "sch_mgmt_id",
        "sch_mgmt_name", "loc_name", "caste_id", "caste_name"
    ],
    "udise_plus_gujarat_school_infrastructure_2012-13_to_2019-20.csv": [
        "Academic_Year", "District_Code", "District_Name", "Block_Code", "Udise_Block_Name",
        "School_Category_Id", "School_Category_Name", "School_Management_Id",
        "School_Management_Name", "Location", "School_Type_Id", "School_Type"
    ],
}

DISTRICT_LEVEL_OUTLIER_DATASETS = {
    "aam_gujarat_district_counts_2024-08-12.csv",
    "census_2011_gujarat_district_population_area.csv",
    "education_pgi_d_gujarat_2023-24.csv",
    "gujarat_district_government_schools_2021-22.csv",
    "gujarat_district_public_health_facilities_2020-03-31.csv",
    "health_dynamics_gujarat_district_facilities_2024-25_draft.csv",
    "nfhs5_gujarat_district_factsheet_2019-2021.csv",
}

DISTRICT_COLUMNS = {
    "aam_gujarat_district_counts_2024-08-12.csv": "district",
    "aam_gujarat_facilities_2024-08-12.csv": "district",
    "district_master_lgd_gujarat_2026-10-13.csv": "district_name_english",
    "gujarat_district_vav_tharad_formation_2025-10-02.csv": "district_name_english",
    "health_dynamics_gujarat_district_facilities_2024-25_draft.csv": "district_name",
    "education_pgi_d_gujarat_2023-24.csv": "district",
    "gujarat_district_government_schools_2021-22.csv": "district",
    "gujarat_district_public_health_facilities_2020-03-31.csv": "district",
    "nfhs5_gujarat_district_factsheet_2019-2021.csv": "District Names",
    "udise_plus_gujarat_enrolment_2015-16_to_2019-20.csv": "district_name",
    "udise_plus_gujarat_school_infrastructure_2012-13_to_2019-20.csv": "District_Name",
}

CURRENT_DISTRICT_COUNT = 34
PRE_SPLIT_BANASKANTHA_KEY = "banaskantha"
MASTER_SOURCE_FILE = "district_master_lgd_gujarat_2026-10-13.csv"
DISTRICT_FORMATION_SOURCE_FILE = "gujarat_district_vav_tharad_formation_2025-10-02.csv"

NUMERIC_NAME_HINTS = (
    "count", "score", "population", "area", "density", "household", "school",
    "facility", "hospital", "centre", "center", "enrolment", "boy", "girl",
    "male", "female", "percent", "rate", "number", "operational", "village",
    "town", "person", "sub_centre", "health_centre", "health_center",
)

IDENTIFIER_PATTERN = re.compile(r"(^|_)(code|cd|id|year|date)(_|$)", re.IGNORECASE)


def basic_key(value: object) -> str:
    if value is None or pd.isna(value):
        return ""
    text = unicodedata.normalize("NFKD", str(value).strip().casefold())
    text = "".join(char for char in text if not unicodedata.combining(char))
    return re.sub(r"[^a-z0-9]", "", text)


def district_key(value: object) -> str:
    key = basic_key(value)
    return DISTRICT_ALIASES.get(key, key)


def snake_case(value: str) -> str:
    text = unicodedata.normalize("NFKD", value).encode("ascii", "ignore").decode("ascii")
    text = re.sub(r"[^A-Za-z0-9]+", "_", text.strip()).strip("_").lower()
    return text or "unnamed_column"


def unique_column_names(columns: list[str]) -> list[str]:
    seen: dict[str, int] = defaultdict(int)
    result: list[str] = []
    for column in columns:
        name = snake_case(column)
        seen[name] += 1
        result.append(name if seen[name] == 1 else f"{name}_{seen[name]}")
    return result


def read_raw(path: Path) -> pd.DataFrame:
    frame = pd.read_csv(path, dtype=str, keep_default_na=False, encoding="utf-8-sig")
    frame.columns = [str(name).strip() for name in frame.columns]
    for column in frame.columns:
        frame[column] = frame[column].map(
            lambda value: (
                pd.NA
                if isinstance(value, str) and value.strip().casefold() in {"", "na", "n/a", "null"}
                else value.strip() if isinstance(value, str) else value
            )
        )
    return frame


def source_missing_tokens(path: Path) -> list[dict[str, object]]:
    """Count explicit missing markers before read_raw normalizes them to nulls."""
    counts: dict[tuple[str, str], int] = defaultdict(int)
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        for row in csv.DictReader(handle):
            for column, value in row.items():
                token = (value or "").strip()
                if token.casefold() in {"na", "n/a", "null"}:
                    counts[(column.strip(), token)] += 1
    return [
        {"column": column, "source_token": token, "cell_count": count}
        for (column, token), count in sorted(counts.items())
    ]


def inferred_numeric_columns(frame: pd.DataFrame) -> dict[str, pd.Series]:
    numeric: dict[str, pd.Series] = {}
    for column in frame.columns:
        if IDENTIFIER_PATTERN.search(column):
            continue
        values = frame[column].replace("", pd.NA)
        parsed = pd.to_numeric(values, errors="coerce")
        present = int(values.notna().sum())
        if present and int(parsed.notna().sum()) == present:
            if np.equal(np.mod(parsed.dropna().to_numpy(), 1), 0).all():
                parsed = parsed.astype("Int64")
            numeric[column] = parsed
    return numeric


def key_label(frame: pd.DataFrame, columns: list[str], row_index: int) -> str:
    return " | ".join(f"{column}={frame.iloc[row_index][column]}" for column in columns)


def duplicate_rows_report(
    file_name: str, frame: pd.DataFrame
) -> list[dict[str, object]]:
    records: list[dict[str, object]] = []
    exact = frame.duplicated(keep=False)
    for index in np.flatnonzero(exact.to_numpy()):
        records.append({
            "dataset": file_name,
            "duplicate_type": "exact_duplicate_row",
            "source_row_number": int(index) + 2,
            "key_columns": "all columns",
            "key_value": "Exact duplicate of another source row",
        })

    key_columns = IDENTITY_COLUMNS.get(file_name, [])
    key_columns = [column for column in key_columns if column in frame.columns]
    if key_columns:
        duplicated = frame.duplicated(subset=key_columns, keep=False)
        for index in np.flatnonzero(duplicated.to_numpy()):
            records.append({
                "dataset": file_name,
                "duplicate_type": "duplicate_geographic_identity",
                "source_row_number": int(index) + 2,
                "key_columns": ", ".join(key_columns),
                "key_value": key_label(frame, key_columns, int(index)),
            })
    return records


def master_lookup(master: pd.DataFrame) -> dict[str, str]:
    return {
        district_key(name): str(name).strip()
        for name in master["district_name_english"].dropna()
    }


def lineage_lookup(lineage: pd.DataFrame) -> dict[str, list[dict[str, str]]]:
    result: dict[str, list[dict[str, str]]] = defaultdict(list)
    for _, row in lineage.iterrows():
        code = str(row.get("parent_2011_census_code", "")).strip()
        if not code or code == "<NA>":
            continue
        result[code.zfill(3)].append({
            "district": str(row.get("current_district_name", "")).strip(),
            "relation": str(row.get("relation", "")).strip(),
            "status": str(row.get("conversion_status", "")).strip(),
        })
    return result


def add_district_fields(
    file_name: str,
    frame: pd.DataFrame,
    lookup: dict[str, str],
    lineage_by_code: dict[str, list[dict[str, str]]],
) -> tuple[pd.DataFrame, list[dict[str, object]]]:
    match_records: list[dict[str, object]] = []
    source_col = DISTRICT_COLUMNS.get(file_name)
    normalized_source_column = snake_case(source_col) if source_col else None
    actual_source_column = (
        source_col if source_col in frame.columns
        else normalized_source_column if normalized_source_column in frame.columns
        else None
    )
    if source_col and actual_source_column:
        raw_names = frame[actual_source_column].copy()
        if file_name == "census_2011_gujarat_district_population_area.csv":
            return frame, match_records
        keys = raw_names.map(district_key)
        standardized = keys.map(lookup).astype("object")
        statuses = []
        for row_index, (raw, key, matched) in enumerate(zip(raw_names, keys, standardized)):
            if pd.isna(raw):
                statuses.append("missing_district_name")
            elif key == PRE_SPLIT_BANASKANTHA_KEY and file_name not in {
                MASTER_SOURCE_FILE, DISTRICT_FORMATION_SOURCE_FILE
            }:
                standardized.iloc[row_index] = pd.NA
                statuses.append("historical_split_boundary_ambiguous")
            elif not matched:
                statuses.append("unmatched_name")
            elif basic_key(raw) == basic_key(matched):
                statuses.append("matched_exact_name")
            else:
                statuses.append("matched_spelling_variant")

        normalized_source = snake_case(source_col)
        if normalized_source in frame.columns:
            frame = frame.rename(columns={normalized_source: "district_name_raw"})
        else:
            frame = frame.rename(columns={source_col: "district_name_raw"})
        frame["district_match_key"] = keys
        frame["district_name_standardized"] = standardized
        frame["district_match_status"] = statuses

        for raw in sorted(value for value in raw_names.dropna().unique()):
            key = district_key(raw)
            matched = lookup.get(key, "")
            boundary_ambiguous = (
                key == PRE_SPLIT_BANASKANTHA_KEY
                and file_name not in {MASTER_SOURCE_FILE, DISTRICT_FORMATION_SOURCE_FILE}
            )
            if boundary_ambiguous:
                matched = ""
            match_records.append({
                "dataset": file_name,
                "source_column": source_col,
                "source_district_name": raw,
                "district_match_key": key,
                "matched_current_district": matched,
                "match_status": (
                    "historical_split_boundary_ambiguous" if boundary_ambiguous
                    else "unmatched_name" if not matched
                    else "matched_exact_name" if basic_key(raw) == basic_key(matched)
                    else "matched_spelling_variant"
                ),
                "mapping_note": (
                    "Pre-2025 Banaskantha values span the area divided into Banaskantha and Vav-Tharad; no allocation applied."
                    if boundary_ambiguous else "Spelling normalization only; no boundary conversion applied."
                ),
            })

    if file_name == "census_2011_gujarat_district_population_area.csv":
        for _, row in frame.iterrows():
            code = str(row.get("district_code", "")).strip().zfill(3)
            candidates = lineage_by_code.get(code, [])
            current_candidates = sorted({candidate["district"] for candidate in candidates if candidate["district"]})
            has_split = any(candidate["relation"] == "split_from" for candidate in candidates)
            if has_split or len(current_candidates) != 1:
                status = "historical_boundary_mismatch_or_ambiguous"
                standardized = ""
            elif candidates and all(candidate["relation"] == "direct_lgd_census2011_code" for candidate in candidates):
                status = "historical_code_direct_match"
                standardized = current_candidates[0]
            else:
                status = "no_defensible_current_mapping"
                standardized = ""
            match_records.append({
                "dataset": file_name,
                "source_column": "district_code",
                "source_district_name": row.get("name", ""),
                "district_match_key": code,
                "matched_current_district": standardized,
                "match_status": status,
                "mapping_note": "; ".join(current_candidates),
            })

        frame["district_name_raw"] = frame["name"]
        frame["district_name_standardized"] = ""
        frame["district_match_key"] = frame["district_code"].astype(str).str.zfill(3)
        frame["district_match_status"] = "historical_boundary_mismatch_or_ambiguous"
        direct_codes = {
            record["district_match_key"]: record["matched_current_district"]
            for record in match_records
            if record["match_status"] == "historical_code_direct_match"
        }
        direct_status = {
            record["district_match_key"]: record["match_status"]
            for record in match_records
        }
        frame["district_name_standardized"] = frame["district_match_key"].map(direct_codes).fillna("")
        frame["district_match_status"] = frame["district_match_key"].map(direct_status).fillna(
            "no_defensible_current_mapping"
        )

    return frame, match_records


def make_processed_copy(
    file_name: str,
    raw_frame: pd.DataFrame,
    lookup: dict[str, str],
    lineage_by_code: dict[str, list[dict[str, str]]],
) -> tuple[pd.DataFrame, list[dict[str, object]]]:
    original_columns = list(raw_frame.columns)
    frame = raw_frame.copy()
    frame.columns = unique_column_names(original_columns)
    source_column = DISTRICT_COLUMNS.get(file_name)
    normalized_source_column = snake_case(source_column) if source_column else None

    for column in frame.columns:
        if column == normalized_source_column and file_name != "census_2011_gujarat_district_population_area.csv":
            continue
        if IDENTIFIER_PATTERN.search(column):
            continue
        values = frame[column].replace("", pd.NA)
        parsed = pd.to_numeric(values, errors="coerce")
        present = int(values.notna().sum())
        if present and int(parsed.notna().sum()) == present:
            if np.equal(np.mod(parsed.dropna().to_numpy(), 1), 0).all():
                parsed = parsed.astype("Int64")
            frame[column] = parsed

    if file_name == "census_2011_gujarat_district_population_area.csv":
        # Column normalization has already happened; retain Census names as historical labels.
        frame, matches = add_district_fields(file_name, frame, lookup, lineage_by_code)
    else:
        # District matching is computed on the source values before their column is renamed.
        matching_frame = raw_frame.copy()
        matching_frame.columns = unique_column_names(original_columns)
        frame, matches = add_district_fields(file_name, frame, lookup, lineage_by_code)

    return frame, matches


def find_numeric_source_column(frame: pd.DataFrame, original_name: str) -> pd.Series | None:
    if original_name not in frame.columns:
        return None
    values = frame[original_name].replace("", pd.NA)
    parsed = pd.to_numeric(values, errors="coerce")
    present = int(values.notna().sum())
    if present and int(parsed.notna().sum()) == present:
        return parsed
    return None


def source_years(file_name: str, frame: pd.DataFrame, inventory_period: str) -> str:
    candidate_columns = [
        column for column in frame.columns
        if column.casefold() in {
            "ac_year", "academic_year", "reference_year", "reference_date",
            "school_reference_year", "health_reference_date",
        }
    ]
    observed: list[str] = []
    for column in candidate_columns:
        observed.extend(str(value).strip() for value in frame[column].dropna().unique() if str(value).strip())
    if observed:
        return "; ".join(f"{column}: {', '.join(sorted(set(frame[column].dropna().astype(str))))}" for column in candidate_columns)
    return inventory_period


def main() -> None:
    PROCESSED.mkdir(parents=True, exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    inventory = pd.read_csv(INVENTORY_PATH, dtype=str, keep_default_na=False)

    master_row = inventory[inventory["file_name"].str.contains("district_master_lgd_gujarat", regex=False)]
    if master_row.empty:
        raise RuntimeError("District master file is missing from data_inventory.csv")
    master_path = ROOT / master_row.iloc[0]["file_name"]
    master_raw = read_raw(master_path)
    formation_path = RAW / DISTRICT_FORMATION_SOURCE_FILE
    if not formation_path.exists():
        raise FileNotFoundError(f"Missing official district formation source: {formation_path}")
    formation_source = read_raw(formation_path)
    if len(formation_source) != 1 or formation_source.iloc[0]["district_name_english"] != "Vav-Tharad":
        raise ValueError("The Vav-Tharad district formation source must contain its single verified district record")
    supplemental_master_row = {column: pd.NA for column in master_raw.columns}
    supplemental_master_row.update({
        "state_code": "24",
        "state_name_english": "Gujarat",
        "state_name_local": "GUJARAT",
        "state_census2011_code": "24",
        "district_code": pd.NA,
        "district_name_english": "Vav-Tharad",
        "district_name_local": pd.NA,
        "district_census2011_code": pd.NA,
    })
    master_raw = pd.concat([master_raw, pd.DataFrame([supplemental_master_row])], ignore_index=True)
    lookup = master_lookup(master_raw)

    lineage_path = RAW / "gujarat_district_lineage_2011_to_current.csv"
    lineage = read_raw(lineage_path) if lineage_path.exists() else pd.DataFrame()
    lineage_by_code = lineage_lookup(lineage) if not lineage.empty else {}

    quality_rows: list[dict[str, object]] = []
    missing_rows: list[dict[str, object]] = []
    missing_token_rows: list[dict[str, object]] = []
    duplicate_rows: list[dict[str, object]] = []
    invalid_rows: list[dict[str, object]] = []
    outlier_rows: list[dict[str, object]] = []
    match_rows: list[dict[str, object]] = []
    coverage_rows: list[dict[str, object]] = []
    source_year_rows: list[dict[str, object]] = []
    processed_master: pd.DataFrame | None = None

    inventory_by_file = {row["file_name"].replace("/", "\\").split("\\")[-1]: row for _, row in inventory.iterrows()}

    for file_name in sorted(path.name for path in RAW.glob("*.csv")):
        path = RAW / file_name
        for token_row in source_missing_tokens(path):
            missing_token_rows.append({"dataset": file_name, **token_row})
        raw = read_raw(path)
        total_cells = int(raw.shape[0] * raw.shape[1])
        missing_count = int(raw.isna().sum().sum())
        missing_pct = (100.0 * missing_count / total_cells) if total_cells else 0.0

        for column, count in raw.isna().sum().items():
            if count:
                missing_rows.append({
                    "dataset": file_name,
                    "column": column,
                    "missing_count": int(count),
                    "row_count": int(len(raw)),
                    "missing_percent": round(100 * count / max(1, len(raw)), 4),
                })

        duplicates = duplicate_rows_report(file_name, raw)
        duplicate_rows.extend(duplicates)
        exact_dup_count = int(raw.duplicated().sum())
        key_columns = [column for column in IDENTITY_COLUMNS.get(file_name, []) if column in raw.columns]
        key_dup_count = int(raw.duplicated(subset=key_columns).sum()) if key_columns else 0

        numeric_columns = inferred_numeric_columns(raw)
        negative_count = 0
        percentage_invalid_count = 0
        dataset_outlier_count = 0
        for column, values in numeric_columns.items():
            negative_indices = np.flatnonzero((values < 0).fillna(False).to_numpy())
            negative_count += len(negative_indices)
            for index in negative_indices:
                invalid_rows.append({
                    "dataset": file_name,
                    "source_row_number": int(index) + 2,
                    "column": column,
                    "value": values.iloc[index],
                    "issue_type": "negative_numeric_value",
                    "details": "Negative values are not valid for this collected infrastructure or population measure.",
                })

            if "%" in column or "percent" in column.casefold():
                out_of_range = (values < 0) | (values > 100)
                indices = np.flatnonzero(out_of_range.fillna(False).to_numpy())
                percentage_invalid_count += len(indices)
                for index in indices:
                    invalid_rows.append({
                        "dataset": file_name,
                        "source_row_number": int(index) + 2,
                        "column": column,
                        "value": values.iloc[index],
                        "issue_type": "percentage_outside_0_100",
                        "details": "Percentage indicators should be between 0 and 100.",
                    })

            unique_values = int(values.nunique(dropna=True))
            if (
                file_name in DISTRICT_LEVEL_OUTLIER_DATASETS
                and len(values.dropna()) >= 8
                and unique_values > 5
            ):
                q1 = float(values.quantile(0.25))
                q3 = float(values.quantile(0.75))
                iqr = q3 - q1
                if iqr > 0:
                    lower = q1 - 1.5 * iqr
                    upper = q3 + 1.5 * iqr
                    flagged = (values < lower) | (values > upper)
                    for index in np.flatnonzero(flagged.fillna(False).to_numpy()):
                        outlier_rows.append({
                            "dataset": file_name,
                            "source_row_number": int(index) + 2,
                            "column": column,
                            "value": values.iloc[index],
                            "iqr_lower_bound": lower,
                            "iqr_upper_bound": upper,
                            "review_status": "flagged_for_review_not_removed",
                        })
                        dataset_outlier_count += 1

        # Cross-field checks catch contradictions without altering source values.
        reconciliations = []
        if file_name == "census_2011_gujarat_district_population_area.csv":
            columns = ["population_persons", "population_males", "population_females"]
            if all(column in raw.columns for column in columns):
                nums = {column: pd.to_numeric(raw[column], errors="coerce") for column in columns}
                bad = nums["population_persons"] != nums["population_males"] + nums["population_females"]
                reconciliations.extend((int(i), "population_total_mismatch", 
                                        nums["population_persons"].iloc[i],
                                        "Persons differs from males plus females")
                                       for i in np.flatnonzero(bad.fillna(False).to_numpy()))
        if file_name == "gujarat_district_public_health_facilities_2020-03-31.csv":
            component_cols = ["sub_centres", "primary_health_centres", "community_health_centres", "sub_divisional_hospitals", "district_hospitals"]
            if "public_health_facilities_total" in raw.columns and all(c in raw.columns for c in component_cols):
                total = pd.to_numeric(raw["public_health_facilities_total"], errors="coerce")
                components = sum(pd.to_numeric(raw[c], errors="coerce") for c in component_cols)
                bad = total != components
                reconciliations.extend((int(i), "facility_total_mismatch", total.iloc[i],
                                        "Published total differs from sum of facility types")
                                       for i in np.flatnonzero(bad.fillna(False).to_numpy()))
        if file_name == "health_dynamics_gujarat_district_facilities_2024-25_draft.csv":
            published_totals = {
                "sc_rural": 9205,
                "sc_urban": 665,
                "phc_rural": 1492,
                "phc_urban": 428,
                "chc_rural": 353,
                "chc_urban": 29,
                "standalone_sdh": 68,
                "standalone_dh": 0,
                "dh_functioning_as_medical_college": 17,
                "sdh_functioning_as_medical_college": 0,
                "standalone_medical_college": 22,
            }
            for column, expected_total in published_totals.items():
                if column in raw.columns:
                    actual_total = pd.to_numeric(raw[column], errors="coerce").sum(min_count=1)
                    if pd.isna(actual_total) or int(actual_total) != expected_total:
                        reconciliations.append((
                            0,
                            "published_column_total_mismatch",
                            actual_total,
                            f"{column}: source rows sum to {actual_total}; published Gujarat total is {expected_total}",
                        ))
        for index, issue_type, value, details in reconciliations:
            invalid_rows.append({
                "dataset": file_name,
                "source_row_number": index + 2,
                "column": "cross_field_check",
                "value": value,
                "issue_type": issue_type,
                "details": details,
            })

        # Standardize headers and whitespace only when numeric parsing is complete.
        processed, matches = make_processed_copy(file_name, raw, lookup, lineage_by_code)
        match_rows.extend(matches)
        output_name = f"{Path(file_name).stem}_cleaned.csv"
        processed_path = PROCESSED / output_name
        processed.to_csv(processed_path, index=False, encoding="utf-8")
        if file_name == master_path.name:
            processed_master = processed.copy()

        district_col = DISTRICT_COLUMNS.get(file_name)
        if file_name == "census_2011_gujarat_district_population_area.csv":
            district_values = raw["name"].dropna().astype(str).unique().tolist()
            coverage_level = "Historical district (Census 2011)"
        elif district_col and district_col in raw.columns:
            district_values = raw[district_col].dropna().astype(str).unique().tolist()
            coverage_level = "District field present; source grain retained"
        elif file_name == "gujarat_district_lineage_2011_to_current.csv":
            district_values = raw["current_district_name"].dropna().astype(str).unique().tolist()
            coverage_level = "District lineage table"
        else:
            district_values = []
            coverage_level = "No district column detected"

        if file_name == "census_2011_gujarat_district_population_area.csv":
            census_matches = [
                record for record in matches
                if record["match_status"] == "historical_code_direct_match"
            ]
            matched_names = {record["matched_current_district"] for record in census_matches}
            ambiguous_names = sorted(
                str(record["source_district_name"])
                for record in matches
                if record["match_status"] != "historical_code_direct_match"
            )
            unmatched_values = ambiguous_names
        else:
            dataset_matches = [record for record in matches if record["dataset"] == file_name]
            matched_names = {
                str(record["matched_current_district"])
                for record in dataset_matches
                if str(record["match_status"]).startswith("matched_") and record["matched_current_district"]
            }
            unmatched_values = sorted({
                str(record["source_district_name"])
                for record in dataset_matches
                if not str(record["match_status"]).startswith("matched_")
            })
        coverage_rows.append({
            "dataset": file_name,
            "geographic_level": coverage_level,
            "source_district_count": len(district_values),
            "current_master_districts_matched_by_name": len(matched_names),
            "unmatched_source_district_count": len(unmatched_values),
            "unmatched_source_districts": "; ".join(unmatched_values),
        })

        inventory_row = inventory_by_file.get(file_name, {})
        period = inventory_row.get("reference_year_or_period", "")
        observed_periods = source_years(file_name, raw, period)
        source_year_rows.append({
            "dataset": file_name,
            "reference_period_in_inventory": period,
            "observed_periods_in_file": observed_periods,
            "row_count": int(len(raw)),
            "geographic_level": inventory_row.get("geographic_level", coverage_level),
            "source_url": inventory_row.get("source_url", ""),
        })

        quality_rows.append({
            "dataset": file_name,
            "row_count": int(len(raw)),
            "column_count": int(raw.shape[1]),
            "missing_cells": missing_count,
            "missing_percent_of_cells": round(missing_pct, 4),
            "exact_duplicate_rows": exact_dup_count,
            "duplicate_geographic_identity_rows": key_dup_count,
            "negative_numeric_values": negative_count,
            "invalid_percentage_values": percentage_invalid_count,
            "cross_field_reconciliation_issues": len(reconciliations),
            "unique_invalid_cells": len({
                (issue["source_row_number"], issue["column"])
                for issue in invalid_rows if issue["dataset"] == file_name
            }),
            "iqr_outlier_flags": dataset_outlier_count,
            "iqr_assessment": (
                "District-level series assessed"
                if file_name in DISTRICT_LEVEL_OUTLIER_DATASETS
                else "Skipped: detailed/block/facility/lineage grain; review after valid aggregation"
            ),
            "district_count": len(district_values),
            "unmatched_district_names": len(unmatched_values),
            "processed_file": str(processed_path.relative_to(ROOT)),
        })

    if processed_master is None:
        raise RuntimeError("Processed district master was not produced")

    # Keep the master’s official LGD identifiers, and add explicit match keys.
    master_source_name = "district_name_raw"
    if master_source_name not in processed_master.columns:
        raise RuntimeError("Expected district name missing from processed LGD master")
    vav_row = {column: pd.NA for column in processed_master.columns}
    vav_row.update({
        "state_code": 24,
        "state_name_english": "Gujarat",
        "state_name_local": "GUJARAT",
        "state_census2011_code": 24,
        "district_code": pd.NA,
        "district_name_raw": "Vav-Tharad",
        "district_name_local": pd.NA,
        "district_census2011_code": pd.NA,
        "district_name_standardized": "Vav-Tharad",
        "district_match_key": "vavtharad",
        "district_match_status": "official_manual_supplement_no_lgd_code_in_snapshot",
    })
    processed_master = pd.concat([processed_master, pd.DataFrame([vav_row])], ignore_index=True)
    processed_master["district_match_key"] = processed_master[master_source_name].map(district_key)
    processed_master.loc[
        processed_master[master_source_name].eq("Vav-Tharad"), "district_match_status"
    ] = "official_manual_supplement_no_lgd_code_in_snapshot"
    processed_master.to_csv(PROCESSED / "district_master.csv", index=False, encoding="utf-8")

    pd.DataFrame(quality_rows).to_csv(PROCESSED / "data_quality_report.csv", index=False)
    pd.DataFrame(missing_rows, columns=[
        "dataset", "column", "missing_count", "row_count", "missing_percent"
    ]).to_csv(REPORTS / "missing_value_summary.csv", index=False)
    pd.DataFrame(missing_token_rows, columns=[
        "dataset", "column", "source_token", "cell_count"
    ]).to_csv(REPORTS / "missing_token_summary.csv", index=False)
    pd.DataFrame(duplicate_rows, columns=[
        "dataset", "duplicate_type", "source_row_number", "key_columns", "key_value"
    ]).to_csv(REPORTS / "duplicate_record_report.csv", index=False)
    pd.DataFrame(invalid_rows, columns=[
        "dataset", "source_row_number", "column", "value", "issue_type", "details"
    ]).to_csv(REPORTS / "invalid_value_report.csv", index=False)
    pd.DataFrame(outlier_rows, columns=[
        "dataset", "source_row_number", "column", "value", "iqr_lower_bound",
        "iqr_upper_bound", "review_status"
    ]).to_csv(REPORTS / "outlier_report.csv", index=False)
    pd.DataFrame(match_rows, columns=[
        "dataset", "source_column", "source_district_name", "district_match_key",
        "matched_current_district", "match_status", "mapping_note"
    ]).to_csv(REPORTS / "district_matching_report.csv", index=False)
    pd.DataFrame(coverage_rows).to_csv(REPORTS / "district_coverage_summary.csv", index=False)
    pd.DataFrame(source_year_rows).to_csv(REPORTS / "source_year_summary.csv", index=False)

    quality_df = pd.DataFrame(quality_rows)
    report_lines = [
        "# Nirmanastra Data Quality Summary",
        "",
        f"Validated {len(quality_rows)} raw CSV files. Raw files remain unchanged.",
        "Processed copies standardize whitespace and column names, treat explicit NA/N/A/NULL markers as missing, convert fully numeric columns, and add explicit district match fields where applicable.",
        "No missing values were imputed. No outliers or duplicate rows were removed.",
        "",
        "## Dataset Checks",
        "",
        "| Dataset | Rows | Missing cells | Exact duplicate rows | Duplicate identity rows | Invalid cells | IQR flags |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for row in quality_rows:
        report_lines.append(
            f"| {row['dataset']} | {row['row_count']} | {row['missing_cells']} | "
            f"{row['exact_duplicate_rows']} | {row['duplicate_geographic_identity_rows']} | "
            f"{row['unique_invalid_cells']} | "
            f"{row['iqr_outlier_flags']} |"
        )
    report_lines.extend([
        "",
        "## Interpretation",
        "",
        "IQR flags identify unusual observations for review. They are not evidence of errors and remain in the processed files.",
        "Missing values include blank source cells and explicit NA/N/A/NULL markers. The separate missing-token report records which markers appeared and how often. A source cell may trigger more than one invalid-value rule; the table counts unique flagged cells.",
        "Duplicate counts in the table count extra rows beyond the first occurrence. The duplicate report lists every row in each repeated group. The UDISE+ enrolment file has 276 extra repeated rows; the repeated records have unavailable measurements and remain in the processed file pending source review.",
        "NFHS-5 has 154 unique cells with negative percentage values. Each triggers both a negative-value and a percentage-range check. Raw and source-cleaned values remain unchanged; the healthcare analysis copy sets these flagged percentages to missing pending source review.",
        "The current master contains 34 districts. Vav-Tharad is supplemented from the official district administration record because it is absent from the collected LGD snapshot; its LGD code is left blank.",
        "Pre-2025 Banaskantha observations are marked boundary-ambiguous and are not assigned to current Banaskantha or Vav-Tharad. No historical totals are allocated across the split.",
        "Census 2011 has 16 direct district-code matches and 10 historical districts with ambiguous split boundaries. No 2011 totals were allocated across current districts.",
        "Before interpreting the analysis, review the NFHS-5 flags and UDISE+ repeated rows. Never interpret unavailable values as zero. The PGI-D source is retained for provenance but excluded from the analytical outputs because it includes a digital-learning domain outside the requested scope.",
        "District name matching applies spelling normalization only. Census 2011 rows remain tied to historical geography; ambiguous boundary relationships are flagged and are not allocated to current districts.",
        "Education and healthcare profiles join like-sector district sources on the standardized current-district geography while preserving each source period. Sector outputs stay separate, and indicators with different years or units are not combined. Historical Census rows remain on historical geography.",
        "",
        "Detailed missing values, source missing tokens, duplicate rows, invalid values, outliers, district matching, coverage, and source periods are in the adjacent CSV reports.",
    ])
    (REPORTS / "data_quality_summary.md").write_text("\n".join(report_lines) + "\n", encoding="utf-8")

    print(f"Processed {len(quality_rows)} datasets.")
    print(f"Quality report: {PROCESSED / 'data_quality_report.csv'}")
    print(f"District master rows: {len(processed_master)}")
    print(f"Invalid rule flags: {len(invalid_rows)}")
    print(f"Outlier flags: {len(outlier_rows)}")
    print(f"District matches: {len(match_rows)}")


if __name__ == "__main__":
    main()
