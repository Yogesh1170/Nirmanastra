"""Collect raw datasets for the Nirmanastra Gujarat infrastructure project.

This script performs collection only. It preserves original downloaded files
where practical and writes Gujarat-specific CSV extracts for analysis.
"""

from __future__ import annotations

import argparse
import csv
import io
import os
import re
import shutil
import time
from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Iterable
from urllib.parse import urlencode, quote, urlsplit, urlunsplit, parse_qsl
from urllib.request import Request, urlopen

import pandas as pd


DATA_GOV_API_KEY = None  # Supply DATA_GOV_API_KEY through the environment when downloading.

PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
SOURCE_FILES_DIR = PROJECT_ROOT / "data" / "source_files"


@dataclass
class InventoryRow:
    dataset_name: str
    sector: str
    source_organization: str
    source_url: str
    download_date: str
    reference_year_or_period: str
    geographic_level: str
    geographic_coverage: str
    file_name: str
    file_format: str
    units_and_definitions: str
    known_limitations: str
    download_and_verification_status: str


def require_data_gov_api_key() -> str:
    key = os.environ.get("DATA_GOV_API_KEY", "").strip()
    if not key:
        raise RuntimeError("Set DATA_GOV_API_KEY in the environment before downloading from data.gov.in.")
    return key


def redact_url(url: str) -> str:
    parts = urlsplit(url)
    query = urlencode([(name, "[REDACTED]" if name.casefold() == "api-key" else value) for name, value in parse_qsl(parts.query, keep_blank_values=True)])
    return urlunsplit((parts.scheme, parts.netloc, parts.path, query, parts.fragment))


def request_bytes(url: str, timeout: int = 180, attempts: int = 3) -> bytes:
    last_error: Exception | None = None
    for attempt in range(1, attempts + 1):
        try:
            req = Request(
                url,
                headers={
                    "User-Agent": "Nirmanastra data collection script/1.0",
                    "Accept": "*/*",
                },
            )
            with urlopen(req, timeout=timeout) as response:
                return response.read()
        except Exception as exc:  # noqa: BLE001 - report final error with source URL context.
            last_error = exc
            if attempt < attempts:
                time.sleep(2 * attempt)
    raise RuntimeError(f"Failed to download {redact_url(url)}: {last_error}")


def save_bytes(url: str, target: Path, timeout: int = 180) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(request_bytes(url, timeout=timeout))


def data_gov_url(resource_id: str, params: dict[str, str | int]) -> str:
    base = f"https://api.data.gov.in/resource/{resource_id}"
    query = {"api-key": require_data_gov_api_key(), **params}
    return f"{base}?{urlencode(query, doseq=True)}"


def data_gov_filter_url(
    resource_id: str,
    *,
    file_format: str,
    offset: int,
    limit: int | str,
    filters: dict[str, str],
) -> str:
    parts = [
        ("api-key", require_data_gov_api_key()),
        ("format", file_format),
        ("offset", str(offset)),
        ("limit", str(limit)),
    ]
    for key, value in filters.items():
        parts.append((f"filters[{key}]", value))
    query = "&".join(f"{quote(k, safe='[]')}={quote(v)}" for k, v in parts)
    return f"https://api.data.gov.in/resource/{resource_id}?{query}"


def download_csv(url: str, target: Path) -> int:
    text = request_bytes(url).decode("utf-8-sig")
    if text.lstrip().startswith("{"):
        raise RuntimeError(f"Expected CSV but received JSON response from {url}: {text[:300]}")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(text, encoding="utf-8", newline="")
    with target.open("r", encoding="utf-8-sig", newline="") as handle:
        return max(0, sum(1 for _ in handle) - 1)


def csv_data_rows(target: Path) -> int:
    with target.open("r", encoding="utf-8-sig", newline="") as handle:
        return max(0, sum(1 for _ in handle) - 1)


def year_range(target: Path, column: str) -> str:
    values = pd.read_csv(target, usecols=[column], dtype=str)[column].dropna().unique().tolist()
    values = sorted(value.strip() for value in values if value and value.strip())
    return f"{values[0]} to {values[-1]}" if values else "Not reported"


def download_paged_csv(
    resource_id: str,
    target: Path,
    *,
    filters: dict[str, str],
    page_size: int = 5000,
    max_pages: int = 100,
    label: str = "",
) -> int:
    target.parent.mkdir(parents=True, exist_ok=True)
    total_rows = 0
    header: list[str] | None = None

    with target.open("w", encoding="utf-8", newline="") as out_handle:
        writer: csv.writer | None = None

        for page_index in range(max_pages):
            offset = page_index * page_size
            url = data_gov_filter_url(
                resource_id,
                file_format="csv",
                offset=offset,
                limit=page_size,
                filters=filters,
            )
            text = request_bytes(url, timeout=240).decode("utf-8-sig")
            if not text.strip():
                break
            if text.lstrip().startswith("{"):
                raise RuntimeError(f"Expected CSV but received JSON response at offset {offset}: {text[:300]}")

            reader = csv.reader(io.StringIO(text))
            rows = list(reader)
            if not rows:
                break

            page_header = rows[0]
            data_rows = rows[1:]
            if header is None:
                header = page_header
                writer = csv.writer(out_handle)
                writer.writerow(header)
            elif page_header != header:
                raise RuntimeError(f"Header changed while paging resource {resource_id} at offset {offset}")

            if not data_rows:
                break
            assert writer is not None
            writer.writerows(data_rows)
            total_rows += len(data_rows)
            if label:
                print(f"{label}: downloaded {total_rows} rows", flush=True)

            if len(data_rows) < page_size:
                break

    return total_rows


def copy_existing_csv(file_name: str) -> Path:
    source = PROJECT_ROOT / file_name
    if not source.exists():
        raise FileNotFoundError(source)
    target = RAW_DIR / file_name
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(source, target)
    return target


def extract_census_gujarat_districts(workbook_path: Path, target: Path) -> int:
    df = pd.read_excel(workbook_path, sheet_name="Sheet1", header=None, skiprows=4, dtype=str)
    df = df.iloc[:, :15]
    df.columns = [
        "state_code",
        "district_code",
        "sub_district_code",
        "geographic_level",
        "name",
        "total_rural_urban",
        "villages_inhabited",
        "villages_uninhabited",
        "towns",
        "households",
        "population_persons",
        "population_males",
        "population_females",
        "area_sq_km",
        "population_density_per_sq_km",
    ]

    for column in df.columns:
        df[column] = df[column].astype(str).str.strip()

    district_rows = df[
        (df["state_code"] == "24")
        & (df["district_code"] != "000")
        & (df["sub_district_code"] == "00000")
        & (df["geographic_level"].str.upper() == "DISTRICT")
        & (df["total_rural_urban"].str.upper() == "TOTAL")
    ].copy()

    numeric_columns = [
        "villages_inhabited",
        "villages_uninhabited",
        "towns",
        "households",
        "population_persons",
        "population_males",
        "population_females",
        "area_sq_km",
        "population_density_per_sq_km",
    ]
    for column in numeric_columns:
        district_rows[column] = pd.to_numeric(district_rows[column], errors="coerce")

    district_rows.insert(1, "state_name", "Gujarat")
    district_rows = district_rows.sort_values(["district_code", "name"])
    target.parent.mkdir(parents=True, exist_ok=True)
    district_rows.to_csv(target, index=False)
    return len(district_rows)


def write_inventory(rows: Iterable[InventoryRow], target: Path) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    generated_rows = [asdict(row) for row in rows]
    fieldnames = list(generated_rows[0].keys())
    generated_names = {str(row["dataset_name"]).casefold() for row in generated_rows}
    preserved_rows: list[dict[str, str]] = []
    if target.exists():
        with target.open("r", encoding="utf-8-sig", newline="") as handle:
            for old_row in csv.DictReader(handle):
                if str(old_row.get("dataset_name", "")).casefold() not in generated_names:
                    preserved_rows.append({field: old_row.get(field, "") for field in fieldnames})
    with target.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(generated_rows)
        writer.writerows(preserved_rows)


def main() -> None:
    parser = argparse.ArgumentParser(description="Collect Nirmanastra raw datasets.")
    parser.add_argument("--download-date", required=True, help="ISO date to record in data_inventory.csv")
    parser.add_argument(
        "--census-download-date",
        help="ISO download date for the Census workbook, if different from --download-date",
    )
    parser.add_argument(
        "--reuse-existing",
        action="store_true",
        help="Reuse non-empty collected files already in data/raw instead of downloading them again",
    )
    args = parser.parse_args()

    RAW_DIR.mkdir(parents=True, exist_ok=True)
    SOURCE_FILES_DIR.mkdir(parents=True, exist_ok=True)

    inventory: list[InventoryRow] = []

    existing_sources = [
        (
            "education_pgi_d_gujarat_2023-24.csv",
            "Education",
            "Ministry of Education, Government of India",
            "https://www.education.gov.in/sites/upload_files/mhrd/files/statistics-new/PGID.pdf",
            "2023-24",
            "District",
            "Gujarat",
            "Scores from PGI-D report. Columns are scores, not physical infrastructure counts.",
            "Existing CSV copied into data/raw; source URL recorded for verification.",
        ),
        (
            "gujarat_district_government_schools_2021-22.csv",
            "Education",
            "Ministry of Education, Government of India",
            "https://www.education.gov.in/sites/upload_files/mhrd/files/parliament_annexure_en/lsuq_646.pdf",
            "2021-22",
            "District",
            "Gujarat",
            "Government school counts and smart classroom/internet availability only.",
            "Existing CSV copied into data/raw; source URL recorded for verification.",
        ),
        (
            "gujarat_district_public_health_facilities_2020-03-31.csv",
            "Healthcare",
            "Ministry of Health and Family Welfare, Government of India",
            "https://www.mohfw.gov.in/sites/default/files/RHS%202019-20_2.pdf",
            "2020-03-31",
            "District",
            "Gujarat",
            "Public rural health facility counts only. Does not include beds or personnel.",
            "Existing CSV copied into data/raw; source URL recorded for verification.",
        ),
        (
            "aam_gujarat_district_counts_2024-08-12.csv",
            "Healthcare",
            "Ministry of Health and Family Welfare, Government of India",
            "https://aam.mohfw.gov.in/assets/State-Operational-excel/Gujarat.xlsx",
            "2024-08-12",
            "District",
            "Gujarat",
            "Operational Ayushman Arogya Mandir facility counts by district.",
            "Existing CSV copied into data/raw; source URL recorded for verification.",
        ),
        (
            "aam_gujarat_facilities_2024-08-12.csv",
            "Healthcare",
            "Ministry of Health and Family Welfare, Government of India",
            "https://aam.mohfw.gov.in/assets/State-Operational-excel/Gujarat.xlsx",
            "2024-08-12",
            "Facility",
            "Gujarat",
            "Facility-level Ayushman Arogya Mandir names with district, taluka, and block.",
            "Existing CSV copied into data/raw; source URL recorded for verification.",
        ),
        (
            "gujarat_district_lineage_2011_to_current.csv",
            "District master",
            "Compiled from LGD and Census district-code evidence",
            "https://data.gov.in/resource/local-government-directory-lgd-districts",
            "2011 to current as recorded in source file",
            "District",
            "Gujarat",
            "Historical lineage helper. Needs review for newly created districts after the file date.",
            "Existing CSV copied into data/raw for audit trail.",
        ),
    ]

    for file_name, sector, organization, url, reference_period, level, coverage, limits, status in existing_sources:
        target = copy_existing_csv(file_name)
        inventory.append(
            InventoryRow(
                dataset_name=Path(file_name).stem,
                sector=sector,
                source_organization=organization,
                source_url=url,
                download_date=args.download_date,
                reference_year_or_period=reference_period,
                geographic_level=level,
                geographic_coverage=coverage,
                file_name=str(target.relative_to(PROJECT_ROOT)),
                file_format="CSV",
                units_and_definitions="See column names and source document.",
                known_limitations=limits,
                download_and_verification_status=status,
            )
        )

    lgd_target = RAW_DIR / f"district_master_lgd_gujarat_{args.download_date}.csv"
    lgd_url = data_gov_filter_url(
        "37231365-78ba-44d5-ac22-3deec40b9197",
        file_format="csv",
        offset=0,
        limit="all",
        filters={"state_name_english": "Gujarat"},
    )
    lgd_rows = (
        csv_data_rows(lgd_target)
        if args.reuse_existing and lgd_target.exists() and lgd_target.stat().st_size > 0
        else download_csv(lgd_url, lgd_target)
    )
    inventory.append(
        InventoryRow(
            dataset_name="Local Government Directory districts for Gujarat",
            sector="District master",
            source_organization="Ministry of Panchayati Raj, Government of India",
            source_url="https://data.gov.in/resource/local-government-directory-lgd-districts",
            download_date=args.download_date,
            reference_year_or_period="Monthly LGD extract, downloaded on collection date",
            geographic_level="District",
            geographic_coverage="Gujarat",
            file_name=str(lgd_target.relative_to(PROJECT_ROOT)),
            file_format="CSV",
            units_and_definitions=f"LGD district identifiers and Census 2011 district codes. Rows collected: {lgd_rows}.",
            known_limitations="Administrative districts can change over time. Use lineage mapping before comparing older data.",
            download_and_verification_status="Downloaded from official data.gov.in API and saved as CSV.",
        )
    )

    nfhs_target = RAW_DIR / "nfhs5_gujarat_district_factsheet_2019-2021.csv"
    nfhs_url = data_gov_filter_url(
        "cf80173e-fece-439d-a0b1-6e9cb510593d",
        file_format="csv",
        offset=0,
        limit="all",
        filters={"State_UT": "Gujarat"},
    )
    nfhs_rows = (
        csv_data_rows(nfhs_target)
        if args.reuse_existing and nfhs_target.exists() and nfhs_target.stat().st_size > 0
        else download_csv(nfhs_url, nfhs_target)
    )
    inventory.append(
        InventoryRow(
            dataset_name="NFHS-5 Gujarat district factsheet indicators",
            sector="Healthcare and demographics",
            source_organization="Ministry of Health and Family Welfare and International Institute for Population Sciences",
            source_url="https://www.data.gov.in/catalog/national-family-health-survey-5-nfhs-5-india-districts-factsheet-data-provisional",
            download_date=args.download_date,
            reference_year_or_period="2019-2021",
            geographic_level="District",
            geographic_coverage="Gujarat",
            file_name=str(nfhs_target.relative_to(PROJECT_ROOT)),
            file_format="CSV",
            units_and_definitions=f"NFHS fact-sheet indicators, mostly percentages. Rows collected: {nfhs_rows}.",
            known_limitations="Survey indicators describe health outcomes, service coverage, and demographics. They are not direct facility-capacity counts.",
            download_and_verification_status="Downloaded from official data.gov.in API and saved as CSV.",
        )
    )

    udise_enrolment_target = RAW_DIR / "udise_plus_gujarat_enrolment_2015-16_to_2019-20.csv"
    prior_enrolment_target = RAW_DIR / "udise_plus_gujarat_enrolment_2019-20.csv"
    if not udise_enrolment_target.exists() and prior_enrolment_target.exists():
        prior_enrolment_target.replace(udise_enrolment_target)
    if args.reuse_existing and udise_enrolment_target.exists() and udise_enrolment_target.stat().st_size > 0:
        udise_enrolment_rows = csv_data_rows(udise_enrolment_target)
    else:
        udise_enrolment_rows = download_paged_csv(
            "2bf668f2-3f8f-49f9-a125-761bff74e1a4",
            udise_enrolment_target,
            filters={"state_name": "Gujarat"},
            label="UDISE enrolment",
        )
    enrolment_period = year_range(udise_enrolment_target, "ac_year")
    inventory.append(
        InventoryRow(
            dataset_name="UDISE+ Gujarat enrolment by school category and social category",
            sector="Education",
            source_organization="Ministry of Education, Department of School Education and Literacy",
            source_url="https://www.data.gov.in/catalog/enrolment-location-school-management-school-category-and-social-category-udise-plus",
            download_date=args.download_date,
            reference_year_or_period=enrolment_period,
            geographic_level="Block and district",
            geographic_coverage="Gujarat",
            file_name=str(udise_enrolment_target.relative_to(PROJECT_ROOT)),
            file_format="CSV",
            units_and_definitions=f"Enrolment counts by class, gender, social category, location, management, and school category. Rows collected: {udise_enrolment_rows}.",
            known_limitations="Granularity is below district and includes category combinations. Aggregate carefully and avoid double counting.",
            download_and_verification_status="Collected from the official data.gov.in API in paged CSV responses. The downloaded year range is recorded above.",
        )
    )

    udise_infra_target = RAW_DIR / "udise_plus_gujarat_school_infrastructure_2012-13_to_2019-20.csv"
    prior_infra_target = RAW_DIR / "udise_plus_gujarat_school_infrastructure_2019-20.csv"
    if not udise_infra_target.exists() and prior_infra_target.exists():
        prior_infra_target.replace(udise_infra_target)
    if args.reuse_existing and udise_infra_target.exists() and udise_infra_target.stat().st_size > 0:
        udise_infra_rows = csv_data_rows(udise_infra_target)
    else:
        udise_infra_rows = download_paged_csv(
            "1d08a062-5a2e-4cb7-9261-10382095c9d7",
            udise_infra_target,
            filters={"state_name": "Gujarat"},
            page_size=1000,
            max_pages=10,
            label="UDISE infrastructure",
        )
    infrastructure_period = year_range(udise_infra_target, "Academic_Year")
    inventory.append(
        InventoryRow(
            dataset_name="UDISE+ Gujarat schools by infrastructure and facilities",
            sector="Education",
            source_organization="Ministry of Education, Department of School Education and Literacy",
            source_url="https://www.data.gov.in/catalog/schools-availability-infrastructure-and-facilities-school-management-and-school-category",
            download_date=args.download_date,
            reference_year_or_period=infrastructure_period,
            geographic_level="Block and district",
            geographic_coverage="Gujarat",
            file_name=str(udise_infra_target.relative_to(PROJECT_ROOT)),
            file_format="CSV",
            units_and_definitions=f"Counts of schools with infrastructure/facility attributes by district, block, location, management, and category. Rows collected: {udise_infra_rows}.",
            known_limitations="Granularity is below district and includes category combinations. Aggregate carefully and avoid double counting.",
            download_and_verification_status="Collected from the official data.gov.in API in paged CSV responses. The downloaded year range is recorded above.",
        )
    )

    census_workbook = SOURCE_FILES_DIR / "census_a1_population_area_2011_india.xlsx"
    census_url = "https://censusindia.gov.in/nada/index.php/catalog/42526/download/46152/A-1_NO_OF_VILLAGES_TOWNS_HOUSEHOLDS_POPULATION_AND_AREA.xlsx"
    if not (args.reuse_existing and census_workbook.exists() and census_workbook.stat().st_size > 0):
        save_bytes(census_url, census_workbook, timeout=240)
    census_target = RAW_DIR / "census_2011_gujarat_district_population_area.csv"
    census_rows = extract_census_gujarat_districts(census_workbook, census_target)
    inventory.append(
        InventoryRow(
            dataset_name="Census 2011 Gujarat district population and area",
            sector="Demographics",
            source_organization="Office of the Registrar General and Census Commissioner, India",
            source_url=census_url,
            download_date=args.census_download_date or args.download_date,
            reference_year_or_period="2011",
            geographic_level="District",
            geographic_coverage="Gujarat districts as defined in Census 2011",
            file_name=str(census_target.relative_to(PROJECT_ROOT)),
            file_format="CSV",
            units_and_definitions=f"Population counts, households, area in sq. km, and density. Rows extracted: {census_rows}.",
            known_limitations="Census 2011 uses historical district boundaries. Do not compare directly with newer 33/34-district data without a defensible lineage mapping.",
            download_and_verification_status=f"Original XLSX saved to {census_workbook.relative_to(PROJECT_ROOT)}; Gujarat district rows extracted to CSV.",
        )
    )

    write_inventory(inventory, PROJECT_ROOT / "data_inventory.csv")
    print(f"Collected {len(inventory)} dataset entries.")
    for row in inventory:
        print(f"- {row.file_name}: {row.download_and_verification_status}")


if __name__ == "__main__":
    main()
