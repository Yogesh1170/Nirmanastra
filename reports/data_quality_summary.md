# Nirmanastra Data Quality Summary

Validated 13 raw CSV files. Raw files remain unchanged.
Processed copies standardize whitespace and column names, treat explicit NA/N/A/NULL markers as missing, convert fully numeric columns, and add explicit district match fields where applicable.
No missing values were imputed. No outliers or duplicate rows were removed.

## Dataset Checks

| Dataset | Rows | Missing cells | Exact duplicate rows | Duplicate identity rows | Invalid cells | IQR flags |
|---|---:|---:|---:|---:|---:|---:|
| aam_gujarat_district_counts_2024-08-12.csv | 33 | 0 | 0 | 0 | 0 | 3 |
| aam_gujarat_facilities_2024-08-12.csv | 10170 | 0 | 0 | 0 | 0 | 0 |
| census_2011_gujarat_district_population_area.csv | 26 | 0 | 0 | 0 | 0 | 18 |
| district_master_lgd_gujarat_2026-10-13.csv | 33 | 2 | 0 | 0 | 0 | 0 |
| education_pgi_d_gujarat_2023-24.csv | 33 | 31 | 0 | 0 | 0 | 2 |
| gujarat_district_government_schools_2021-22.csv | 33 | 0 | 0 | 0 | 0 | 4 |
| gujarat_district_lineage_2011_to_current.csv | 36 | 36 | 0 | 0 | 0 | 0 |
| gujarat_district_public_health_facilities_2020-03-31.csv | 33 | 0 | 0 | 0 | 0 | 7 |
| gujarat_district_vav_tharad_formation_2025-10-02.csv | 1 | 1 | 0 | 0 | 0 | 0 |
| health_dynamics_gujarat_district_facilities_2024-25_draft.csv | 33 | 0 | 0 | 0 | 0 | 13 |
| nfhs5_gujarat_district_factsheet_2019-2021.csv | 33 | 0 | 0 | 0 | 154 | 83 |
| udise_plus_gujarat_enrolment_2015-16_to_2019-20.csv | 4965 | 27840 | 276 | 276 | 0 | 0 |
| udise_plus_gujarat_school_infrastructure_2012-13_to_2019-20.csv | 9974 | 3029 | 0 | 0 | 0 | 0 |

## Interpretation

IQR flags identify unusual observations for review. They are not evidence of errors and remain in the processed files.
Missing values include blank source cells and explicit NA/N/A/NULL markers. The separate missing-token report records which markers appeared and how often. A source cell may trigger more than one invalid-value rule; the table counts unique flagged cells.
Duplicate counts in the table count extra rows beyond the first occurrence. The duplicate report lists every row in each repeated group. The UDISE+ enrolment file has 276 extra repeated rows; the repeated records have unavailable measurements and remain in the processed file pending source review.
NFHS-5 has 154 unique cells with negative percentage values. Each triggers both a negative-value and a percentage-range check. Raw and source-cleaned values remain unchanged; the healthcare analysis copy sets these flagged percentages to missing pending source review.
The current master contains 34 districts. Vav-Tharad is supplemented from the official district administration record because it is absent from the collected LGD snapshot; its LGD code is left blank.
Pre-2025 Banaskantha observations are marked boundary-ambiguous and are not assigned to current Banaskantha or Vav-Tharad. No historical totals are allocated across the split.
Census 2011 has 16 direct district-code matches and 10 historical districts with ambiguous split boundaries. No 2011 totals were allocated across current districts.
Before interpreting the analysis, review the NFHS-5 flags and UDISE+ repeated rows. Never interpret unavailable values as zero. The PGI-D source is retained for provenance but excluded from the analytical outputs because it includes a digital-learning domain outside the requested scope.
District name matching applies spelling normalization only. Census 2011 rows remain tied to historical geography; ambiguous boundary relationships are flagged and are not allocated to current districts.
Education and healthcare profiles join like-sector district sources on the standardized current-district geography while preserving each source period. Sector outputs stay separate, and indicators with different years or units are not combined. Historical Census rows remain on historical geography.

Detailed missing values, source missing tokens, duplicate rows, invalid values, outliers, district matching, coverage, and source periods are in the adjacent CSV reports.
