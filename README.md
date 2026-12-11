# NIRMANASTRA — Gujarat Education and Healthcare Data

Nirmanastra brings together public Gujarat district data for education and healthcare, checks source quality, explores indicator-level gaps, and presents the results in an interactive Streamlit dashboard. Digital connectivity is excluded at the user's request. Road access is shown only as partial official context because the collected sources do not support a complete district comparison.

## What is included

- `data/raw/` — source CSVs plus a clearly labeled partial road-density extract transcribed from the official report.
- `data/source_files/` — supporting source workbooks and files where available.
- `data/processed/` — normalized source copies and district-level analytical tables.
- `data_inventory.csv` — source organization, URL, date/period, geography, units, and known limitations.
- `reports/` — source coverage, missingness, duplicates, invalid values, outliers, district matching, EDA summary, and data gaps.
- `reports/figures/` — EDA charts with reference periods in their titles.
- `notebooks/` — the four documented project stages.
- `scripts/` — reproducible collection, validation, analytical-table, EDA, and feature-building code.
- `app.py` — district-first facility review, readable school gap comparisons, zero-first medical facility records with district/type filters, partial road context, district profiles, maps, and data-quality views.
- `scripts/ml_alert_detection.py` — separate source-period-specific education and healthcare Isolation Forest alert pipelines.
- `docs/ML_ALERT_DETECTION.md` — preprocessing, model design, actual results, workflow diagram, limitations, and viva notes.
- `Start_Nirmanastra.bat` — double-click Windows launcher; opens a small status window with Start, Open, Stop, project folder, and log controls.
- `launcher.pyw` — the Windows GUI used by the launcher.
- `data/raw/gujarat_district_boundaries_arcgis_2025.geojson` — local map geometry; it contains 33 pre-split shapes, so the old Banas Kantha polygon is shown as unassigned and no Vav-Tharad boundary is invented.

## Run the project

Use Python 3.10 or newer. In PowerShell from this folder:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

The command above installs the dashboard and data-pipeline runtime. To execute or edit the included notebooks, install the optional notebook environment as well:

```powershell
python -m pip install -r requirements-notebooks.txt
```

If the folder was copied from another computer, delete or rename the old `.venv` first. Virtual environments contain absolute machine-specific paths and are not portable. `Start_Nirmanastra.bat` now detects a stale environment and reports the repair command instead of silently failing.

Run the lightweight project integrity checks after setup:

```powershell
.\.venv\Scripts\python -m unittest discover -s tests -v
```

`data/raw/` is the canonical source-data location. A small set of identical CSV files remains at the project root for backward compatibility; the integrity test fails if those compatibility copies diverge from `data/raw/`.

Run the notebooks in order: `01_data_collection.ipynb`, `02_data_validation.ipynb`, `03_eda.ipynb`, then `04_feature_engineering.ipynb`. The collected raw data is included, so running these notebooks does not require internet access or an API key.

The equivalent script sequence is:

```powershell
python scripts/validate_datasets.py
python scripts/build_analytical_datasets.py
python scripts/run_eda.py
python scripts/build_features.py
```

The **ML Alert Detection** page adds two independent unsupervised models. Education uses seven UDISE+ school-facility coverage indicators from 2019–20; healthcare uses five facility-type counts from the 2024–25 Health Dynamics draft. Each model standardizes and imputes its own same-period numeric data, preserves district names for display, and lets the user adjust the Isolation Forest contamination threshold. Alerts mean unusual patterns relative to the available district sample, not verified service deficiencies. No accuracy, precision, recall, or F1 is reported because there is no labelled ground truth.

At the documented default contamination of 0.10, the current checked-in inputs produced 32 districts / 4 alerts / 28 no-alert for Education, and 32 / 4 / 28 for Healthcare. Run the reports with:

```powershell
python scripts/ml_alert_detection.py --contamination 0.10
```

Results are written to `reports/ml_alerts/`; see `docs/ML_ALERT_DETECTION.md` for the selected features, score distribution, methodology, and limitations.

Start the dashboard from the project folder after installing `requirements.txt`:

```powershell
.\.venv\Scripts\Activate.ps1
streamlit run app.py
```

For a point-and-click start, double-click `Start_Nirmanastra.bat` in this folder. In the launcher, choose **Start dashboard** to launch it and open your browser, or **Open dashboard** if it is already running. **Stop my server** stops only a server started by that launcher window.

For a headless/background start, run `Run_Nirmanastra_Server.cmd`. It keeps the Streamlit process attached to that command session and writes output under `reports/`.

The collector in `scripts/collect_datasets.py` is available for refreshing sources. Data.gov.in downloads require a personal API key supplied through the `DATA_GOV_API_KEY` environment variable; do not place a key in source code or commit it. Use `python scripts/collect_datasets.py --help` to see the refresh options. Collection can fail when the source API, network, or a source file changes; the included raw files remain the reproducible input for the current analysis.

## Analytical scope and interpretation

- The current district master has 34 districts. The collected LGD snapshot has 33; Vav-Tharad is supplemented from the official Gujarat district administration record, with its LGD code left blank because no code was available in that snapshot. Historical Census 2011 boundaries remain unchanged.
- Education combines government-school indicators (2021–22), UDISE+ enrolment (2019–20), and UDISE+ infrastructure (2015–16, 2018–19, and 2019–20). PGI-D remains in raw and validation records but is excluded from analysis because it includes a digital-learning domain.
- The pre-split 2019–20 enrolment source has 33 district geographies, of which 32 match current districts. Earlier-year extracts have only a few districts with any enrolment values. UDISE+ infrastructure has 33 pre-split districts in its complete source years and 32 current matches; partial-coverage years remain in the coverage report.
- Healthcare combines Rural Health Statistics (31 March 2020), Ayushman Arogya Mandir counts (12 August 2024), NFHS-5 district indicators (2019–21), and the Ministry's 2024–25 Health Dynamics district-facility table (as of 31 March 2025). The Health Dynamics report is labeled draft and its 33-district Gujarat table predates the Vav-Tharad split. Pre-split Banaskantha values are not assigned to either current district. Invalid negative NFHS percentage cells are set to missing only in the healthcare analytical copy; raw values and flags are retained.
- Legacy district sources that contain Banaskantha before the 2025 split have no current-district assignment for either Banaskantha or Vav-Tharad. The affected profile fields remain missing, not zero.
- Digital connectivity fields, including school internet measures, are excluded from the dashboard's analysis, charts, and feature views. Road data are requested for context, but the collected sources do not contain a complete current district series; the dashboard shows only the partial official road figures available in the 2023 DGGI summary and does not rank the remaining districts. Original files and validation copies are preserved for audit; PGI-D is excluded from dashboard analysis because it includes a digital-learning domain.
- School coverage and survey indicators compare one selected measure at a time with the median among districts that have valid values. This is a relative signal, not an adequacy standard or a combined development ranking. The medical view surfaces source-reported zero-count categories first, keeps missing matches distinct from zero, and shows counts without population adjustment; a zero in one source category is not proof that the district has no related service.
- PCA is included as an exploratory view of 2019–20 school-facility coverage. The first component explains only about 31% of the variance and has mixed indicator loadings, so the app does not publish it as a single infrastructure index. Clustering is not forced on this small, incomplete district sample.
- The map uses a locally stored ArcGIS-hosted layer last edited 10 December 2025. It has 33 pre-split polygons; the old Banas Kantha polygon is shown as historical/unassigned. Map-based indicator comparisons cover 32 exact current-district matches and do not display a separate Vav-Tharad boundary.
- Derived rates use source-provided denominators for the same indicator and period. No population-adjusted facility rates or cross-sector composite scores are produced.
- Feature columns retain source counts, periods, denominators, and units in `data/processed/feature_dictionary.csv`. Standardized values are descriptive transformations; they are not priority rankings.

## Known data gaps

See `reports/data_gaps.csv` for the full register. The major limitations are:

1. A current district-level population denominator is unavailable for all 34 districts because Census 2011 boundaries cannot be defensibly allocated to the current geography.
2. No verified Gujarat district-level beds or health workforce series was located. Health Dynamics 2024–25 provides district facility counts but not district-level beds or staffing, and is labeled draft.
3. A complete district-level UDISE+ infrastructure series newer than 2019–20 is not present in the collected extracts; the newer official report located during collection is state-level.
4. District-wide enrolment comparisons before 2019–20 are not supported by the incomplete values in the UDISE+ extract.
5. NFHS-6 district fact-sheet compendiums were announced by IIPS, but its guest-download form requests personal details. The dataset was not downloaded because those details were not provided.
6. The hosted map geometry contains 33 pre-split polygons, so it cannot draw separate current shapes for Banaskantha and Vav-Tharad. The dashboard marks the merged historical area as unassigned.
7. A complete district-wise road length and condition series is not present. Only the three highest road-density values named in the 2023 DGGI summary are transcribed into the project; they do not support a complete current-district road comparison.

These gaps are documented rather than filled with estimates. The data and analysis are suitable for scoped descriptive exploration; they do not establish service adequacy or causal effects.

## Official source references

- [UDISE+ enrolment catalogue](https://www.data.gov.in/catalog/enrolment-location-school-management-school-category-and-social-category-udise-plus)
- [UDISE+ 2023–24 report](https://dsel.education.gov.in/sites/default/files/statistics/report_in_PDF/udise_report_nep_23_24.pdf)
- [Rural Health Statistics 2021–22](https://www.mohfw.gov.in/sites/default/files/RHS%202021-22.pdf)
- [NFHS-5 district factsheet catalogue](https://www.data.gov.in/catalog/national-family-health-survey-5-nfhs-5-india-districts-factsheet-data-provisional)
- [Health Dynamics of India 2024–25 draft report](https://www.mohfw-dohfw.gov.in/static/uploads/2026/10/ad371537b4765ba9d19b44c338e099d6.pdf)
- [Vav-Tharad district history](https://vavtharad.nic.in/about-district/history/)
- [IIPS NFHS updates](https://www.nfhsiips.in/nfhsuser/whatsnew.php)
- [Gujarat District Good Governance Index 2023](https://darpg.gov.in/sites/default/files/Gujarat_GGI.pdf) — partial road-density context; the report summary does not provide a complete current-district road table.

