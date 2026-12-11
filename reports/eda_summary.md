# Nirmanastra Exploratory Data Analysis

## Scope and method

EDA uses the collected Gujarat education and healthcare sources, harmonized to the current 34-district geography. Connectivity measures are excluded as requested. PGI-D is retained in raw and validation files but excluded from analysis because it includes a digital-learning domain. No predictive model, clustering, production dashboard, or composite infrastructure score was built.
Education and healthcare profile files retain a separate reference year/date beside each source. The Census 2011 baseline remains on historical boundaries and is not merged into current-district comparisons.

## Dataset coverage

The inventory contains 13 raw source CSVs. Current education and healthcare profiles each contain 34 districts. Legacy education, RHS, AAM, and NFHS-5 sources have at most 32 directly matched districts because the old Banaskantha geography predates the Vav-Tharad split; unmatched values remain missing. UDISE+ infrastructure has complete source coverage in 2015–16, 2018–19, and 2019–20 across 33 pre-split districts, with 32 current matches.
Census 2011 has 16 direct current-district matches and 10 historical boundary-ambiguous districts. No 2011 totals were allocated to current districts.

## Education observations

For 2021–22, the median smart-classroom share among the 32 matched districts with values is 19.7%; the district range is 6.8% (Arvalli) to 71.4% (Botad). These are raw facility coverage shares, not adequacy ratings.
The 2019–20 UDISE+ district aggregates contain values for 32 current districts. They report 1,778,993 enrolments across the extracted grade, gender, school-management, location, school-category, and social-category partitions. The totals are not adjusted for school-age population.

## Healthcare observations

Rural Health Statistics reports a median of 337 public rural health facilities across 32 matched districts on 31 March 2020, ranging from 82 (Dangs) to 757 (Dahod). This excludes private facilities and says nothing about beds or staffing.
The AAM district extract reports a median of 288 operational facilities across 32 matched districts on 12 August 2024, ranging from 70 (Dangs) to 524 (Surat). Counts are not population-adjusted.
The Ministry's 2024–25 draft Health Dynamics table has rural sub-centre, PHC, and CHC counts for 32 currently matched districts. Across those districts, rural sub-centres range from 68 to 637, rural PHCs from 10 to 97, and rural CHCs from 3 to 21. The report is labeled draft and the Gujarat table predates the district split, so these figures are provisional and old Banaskantha is not allocated.
The NFHS-5 district factsheet is a survey of health outcomes and service coverage, not a facility-capacity dataset. Invalid negative percentages were set to missing in the healthcare analysis copy; raw values remain in source files and the invalid-value report.

### Selected NFHS-5 indicators

| Indicator | Valid districts | Mean (%) | Min (%) | Max (%) |
|---|---:|---:|---:|---:|
| stunting | 32 | 38.6 | 18.2 | 55.3 |
| wasting | 32 | 26.2 | 17.3 | 40.9 |
| underweight | 32 | 40.2 | 25.5 | 53.1 |
| child anaemia | 32 | 79.9 | 66.7 | 93.2 |

## Relationships

Across 32 districts, the Spearman correlation between NFHS-5 child stunting and underweight prevalence is 0.68 (descriptive; p<0.001). The indicators are related health outcomes from the same survey. This association does not establish causation.
No cross-sector causal claims are made. Counts from different years or with different denominators are not treated as directly comparable.

## Data quality and limits

The quality audit recorded 30,939 missing cells across the raw tables, including literal UDISE+ `NA` markers. It recorded 130 IQR flags; they remain in the data and require contextual review.
The current district master includes Vav-Tharad, created from Banaskantha effective 2025-10-02; its LGD code is not present in the collected LGD snapshot. Historical Banaskantha records are not divided between the current districts. Census 2011 cannot supply a consistent current-district population denominator for all 34 districts.
The source-level numeric summaries omit source cells flagged in the invalid-value report; raw files and audit values remain available. The source-year, missing-value, duplicate, invalid-value, outlier, district-matching, and coverage reports preserve the detailed audit trail. See `reports/data_gaps.csv` for indicators not available at district level.

## Figures

Figures are saved in `reports/figures/`. Each title or caption includes the relevant reference period. Category frequencies count source rows, not students or schools.

## Next methodological boundary

Population-adjusted health-facility rates are omitted because the population baseline is Census 2011 and its district boundaries do not map cleanly to all current districts. Beds and health personnel are not compared because no verified district-level Gujarat series was found in the collected sources. NFHS-6 district fact sheets were located, but the IIPS public guest-download form requests personal details; no details were supplied or entered.
