"""Run reproducible EDA and save summary tables, observations, and figures."""

from __future__ import annotations

import re
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import seaborn as sns
from scipy.stats import spearmanr


ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
PROCESSED = ROOT / "data" / "processed"
REPORTS = ROOT / "reports"
FIGURES = REPORTS / "figures"
KEY = "district_name_standardized"
CURRENT_DISTRICT_COUNT = 34
EXCLUDED_ANALYTICAL_DATASETS = {"education_pgi_d_gujarat_2023-24.csv"}

NFHS_INDICATORS = {
    "stunting": "nfhs5_children_under_5_years_who_are_stunted_height_for_age_18",
    "wasting": "nfhs5_children_under_5_years_who_are_wasted_weight_for_height_18",
    "underweight": "nfhs5_children_under_5_years_who_are_underweight_weight_for_age_18",
    "child_anaemia": "nfhs5_children_age_6_59_months_who_are_anaemic_11_0_g_dl_22",
}


def load(name: str, folder: Path = PROCESSED) -> pd.DataFrame:
    return pd.read_csv(folder / name, low_memory=False)


def save_figure(name: str) -> None:
    plt.tight_layout()
    plt.savefig(FIGURES / name, dpi=180, bbox_inches="tight", facecolor="white")
    plt.close()


def source_profiles() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    inventory = pd.read_csv(ROOT / "data_inventory.csv")
    quality = load("data_quality_report.csv")
    invalid_report = load("invalid_value_report.csv", REPORTS)
    source_years = load("source_year_summary.csv", REPORTS).set_index("dataset")
    coverage = load("district_coverage_summary.csv", REPORTS)
    quality_map = quality.set_index("dataset")
    coverage_map = coverage.set_index("dataset")
    profile_rows = []
    descriptive_rows = []
    category_rows = []

    for _, metadata in inventory.iterrows():
        if str(metadata.get("file_format", "CSV")).strip().casefold() != "csv":
            continue
        dataset = Path(str(metadata["file_name"]).replace("\\", "/")).name
        frame = pd.read_csv(RAW / dataset, low_memory=False, na_values=["NA", "N/A", "NULL"])
        invalid = invalid_report.loc[invalid_report["dataset"].eq(dataset)].drop_duplicates(
            subset=["source_row_number", "column"]
        )
        for _, issue in invalid.iterrows():
            row_index = int(issue["source_row_number"]) - 2
            column = issue["column"]
            if 0 <= row_index < len(frame) and column in frame:
                frame.at[row_index, column] = np.nan
        q = quality_map.loc[dataset]
        c = coverage_map.loc[dataset]
        year = source_years.loc[dataset]
        profile_rows.append({
            "dataset": dataset,
            "sector": metadata["sector"],
            "rows": len(frame),
            "columns": frame.shape[1],
            "missing_cells": int(q["missing_cells"]),
            "missing_percent_of_cells": float(q["missing_percent_of_cells"]),
            "invalid_cells_excluded_from_numeric_summaries": int(len(invalid)),
            "districts_in_source": int(c["source_district_count"]),
            "current_districts_matched": int(c["current_master_districts_matched_by_name"]),
            "unmatched_districts": int(c["unmatched_source_district_count"]),
            "geographic_level": metadata["geographic_level"],
            "reference_period": metadata["reference_year_or_period"],
            "observed_periods_in_file": year["observed_periods_in_file"],
            "source_url": metadata["source_url"],
        })

        for column in frame.columns:
            if dataset in EXCLUDED_ANALYTICAL_DATASETS:
                continue
            if re.search(r"internet|connectivity", column, re.IGNORECASE):
                continue
            if re.search(r"(^|_)(code|cd|id|year|date)(_|$)", column.casefold()):
                continue
            values = pd.to_numeric(frame[column], errors="coerce")
            valid = values.dropna()
            if len(valid) >= 2:
                desc = valid.describe(percentiles=[0.25, 0.5, 0.75])
                descriptive_rows.append({
                    "dataset": dataset,
                    "variable": column,
                    "n": int(desc["count"]),
                    "mean": float(desc["mean"]),
                    "std": float(desc["std"]) if pd.notna(desc["std"]) else np.nan,
                    "min": float(desc["min"]),
                    "p25": float(desc["25%"]),
                    "median": float(desc["50%"]),
                    "p75": float(desc["75%"]),
                    "max": float(desc["max"]),
                })

        text_columns = [
            column for column, dtype in frame.dtypes.items()
            if str(dtype).casefold() in {"object", "str", "string"}
        ]
        for column in text_columns:
            if dataset in EXCLUDED_ANALYTICAL_DATASETS:
                continue
            if re.search(r"internet|connectivity", column, re.IGNORECASE):
                continue
            if re.search(r"district|block|taluka|url|source|date|year|code|id", column, re.IGNORECASE):
                continue
            n_categories = int(frame[column].nunique(dropna=True))
            if 2 <= n_categories <= 25:
                counts = frame[column].fillna("(missing)").astype(str).value_counts(dropna=False)
                category_rows.extend({
                    "dataset": dataset,
                    "variable": column,
                    "category": category,
                    "source_rows": int(count),
                    "interpretation": "Frequency of source rows/categories; not a count of schools or students.",
                } for category, count in counts.items())

    profiles = pd.DataFrame(profile_rows)
    descriptive = pd.DataFrame(descriptive_rows)
    categories = pd.DataFrame(category_rows)
    profiles.to_csv(REPORTS / "dataset_profile.csv", index=False)
    descriptive.to_csv(REPORTS / "descriptive_statistics.csv", index=False)
    categories.to_csv(REPORTS / "category_frequency.csv", index=False)
    return profiles, descriptive, categories


def chart_missingness(profiles: pd.DataFrame) -> None:
    plot = profiles.sort_values("missing_percent_of_cells")
    plt.figure(figsize=(12, 7))
    sns.barplot(data=plot, x="missing_percent_of_cells", y="dataset", color="#3b82a0")
    plt.xlabel("Missing cells (% of source table)")
    plt.ylabel("")
    plt.title("Missingness by source dataset")
    save_figure("missingness_by_dataset.png")


def chart_udise_coverage() -> None:
    enrol = load("udise_enrolment_year_coverage.csv")
    infra = load("udise_infrastructure_year_coverage.csv")
    fig, axes = plt.subplots(1, 2, figsize=(15, 5))
    sns.barplot(data=enrol, x="academic_year", y="districts_with_rows", color="#4c956c", ax=axes[0])
    axes[0].axhline(CURRENT_DISTRICT_COUNT, color="#b44", linestyle="--", linewidth=1)
    axes[0].set(ylim=(0, 36), xlabel="Academic year", ylabel="Matched current districts with rows", title="UDISE+ enrolment coverage")
    axes[0].tick_params(axis="x", rotation=35)
    sns.barplot(data=infra, x="academic_year", y="districts_with_rows", color="#477998", ax=axes[1])
    axes[1].axhline(CURRENT_DISTRICT_COUNT, color="#b44", linestyle="--", linewidth=1)
    axes[1].set(ylim=(0, 36), xlabel="Academic year", ylabel="Matched current districts with rows", title="UDISE+ infrastructure coverage")
    axes[1].tick_params(axis="x", rotation=35)
    fig.suptitle("District coverage differs by year; only full-coverage years support statewide comparison", y=1.03)
    save_figure("udise_district_coverage_by_year.png")


def chart_education() -> None:
    education = load("education_cleaned.csv")
    education["functional_smart_classroom_share_pct"] = (
        100 * pd.to_numeric(education["schools_with_functional_smart_classrooms"], errors="coerce")
        / pd.to_numeric(education["total_government_schools"], errors="coerce")
    )
    smart = education.dropna(subset=["functional_smart_classroom_share_pct"]).sort_values(
        "functional_smart_classroom_share_pct", ascending=True
    )
    plt.figure(figsize=(13, 10))
    y = np.arange(len(smart))
    plt.barh(y - 0.18, 100 * smart["schools_with_smart_classrooms"] / smart["total_government_schools"],
             height=0.35, color="#e9c46a", label="Schools with a smart classroom")
    plt.barh(y + 0.18, 100 * smart["schools_with_functional_smart_classrooms"] / smart["total_government_schools"],
             height=0.35, color="#2a9d8f", label="Schools with a functional smart classroom")
    plt.yticks(y, smart[KEY], fontsize=8)
    plt.xlabel("Share of government schools (%)")
    plt.ylabel("")
    plt.title("Government school smart-classroom coverage, 2021–22")
    plt.legend(loc="lower right", frameon=False)
    save_figure("smart_classroom_coverage_2021_22.png")

    infra_cols = {
        "Functional drinking water": "udise_functional_drinking_water_2019_20",
        "Functional electricity": "udise_functional_electricity_2019_20",
        "Functional boys' toilet": "udise_functional_boy_toilet_2019_20",
        "Functional girls' toilet": "udise_functional_girl_toilet_2019_20",
    }
    rate_rows = []
    denom = education["udise_total_number_of_schools_2019_20"]
    for label, column in infra_cols.items():
        part = education[[KEY, column]].copy()
        part["indicator"] = label
        part["coverage_pct"] = 100 * part[column] / denom
        rate_rows.append(part[[KEY, "indicator", "coverage_pct"]])
    rates = pd.concat(rate_rows, ignore_index=True)
    plt.figure(figsize=(15, 9))
    sns.boxplot(data=rates, x="coverage_pct", y="indicator", color="#8ecae6")
    sns.stripplot(data=rates, x="coverage_pct", y="indicator", color="#264653", size=3, alpha=0.55)
    plt.xlabel("Schools reporting the facility (% of district total), 2019–20")
    plt.ylabel("")
    plt.title("UDISE+ school facility coverage across matched current districts, 2019–20")
    save_figure("udise_facility_coverage_distributions_2019_20.png")


def chart_healthcare() -> None:
    health = load("healthcare_cleaned.csv")
    facility_cols = {
        "Sub-centres": "rhs_sub_centres",
        "Primary health centres": "rhs_primary_health_centres",
        "Community health centres": "rhs_community_health_centres",
        "Sub-divisional hospitals": "rhs_sub_divisional_hospitals",
        "District hospitals": "rhs_district_hospitals",
    }
    plot = health.dropna(subset=["rhs_public_health_facilities_total"]).sort_values(
        "rhs_public_health_facilities_total"
    )
    left = np.zeros(len(plot))
    plt.figure(figsize=(14, 10))
    palette = sns.color_palette("crest", n_colors=len(facility_cols))
    for (label, column), color in zip(facility_cols.items(), palette):
        values = plot[column].to_numpy()
        plt.barh(plot[KEY], values, left=left, label=label, color=color)
        left += values
    plt.xlabel("Reported facility count")
    plt.ylabel("")
    plt.title("Public rural health facilities by type, 31 March 2020")
    plt.legend(loc="lower right", frameon=False)
    save_figure("rhs_facility_counts_by_district_2020.png")

    aam = health.dropna(subset=["aam_operational_aam_count"]).sort_values("aam_operational_aam_count")
    plt.figure(figsize=(13, 9))
    sns.barplot(data=aam, x="aam_operational_aam_count", y=KEY, color="#e76f51")
    plt.xlabel("Operational Ayushman Arogya Mandirs (count)")
    plt.ylabel("")
    plt.title("Operational Ayushman Arogya Mandirs by district, 12 August 2024")
    save_figure("aam_operational_counts_2024.png")

    hdi_cols = {
        "Rural sub-centres": "hdi_sc_rural_2024_25",
        "Urban sub-centres": "hdi_sc_urban_2024_25",
        "Rural PHCs": "hdi_phc_rural_2024_25",
        "Urban PHCs": "hdi_phc_urban_2024_25",
        "Rural CHCs": "hdi_chc_rural_2024_25",
        "Urban CHCs": "hdi_chc_urban_2024_25",
    }
    hdi_plot = health.dropna(subset=list(hdi_cols.values())).copy()
    hdi_plot = hdi_plot.sort_values("hdi_sc_rural_2024_25")
    left = np.zeros(len(hdi_plot))
    plt.figure(figsize=(14, 9))
    palette = sns.color_palette("flare", n_colors=len(hdi_cols))
    for (label, column), color in zip(hdi_cols.items(), palette):
        values = pd.to_numeric(hdi_plot[column], errors="coerce").to_numpy()
        plt.barh(hdi_plot[KEY], values, left=left, label=label, color=color)
        left += values
    plt.xlabel("Reported functional facility count")
    plt.ylabel("")
    plt.title(f"Health Dynamics 2024–25 draft: rural and urban SC/PHC/CHC counts (n={len(hdi_plot)} matched districts)")
    plt.legend(loc="lower right", frameon=False, ncol=2)
    save_figure("health_dynamics_facility_counts_2024_25_draft.png")

    invalid_count = int(health["nfhs5_invalid_percentage_cells_set_missing"].sum())
    if invalid_count:
        note = f"{invalid_count} out-of-range source cells are missing in this analysis copy; raw values remain in source files."
    else:
        note = "No source percentage values were removed in this analysis copy."
    indicators = [column for column in NFHS_INDICATORS.values() if column in health]
    indicators = [column for column in indicators if pd.to_numeric(health[column], errors="coerce").notna().sum() >= 8]
    if indicators:
        labels = [next(label for label, name in NFHS_INDICATORS.items() if name == column) for column in indicators]
        long = health[[KEY, *indicators]].melt(id_vars=KEY, var_name="indicator", value_name="percent")
        label_map = dict(zip(indicators, labels))
        long["indicator"] = long["indicator"].map(label_map)
        fig, axes = plt.subplots(len(indicators), 2, figsize=(12, 3.3 * len(indicators)), squeeze=False)
        for row, (indicator, label) in enumerate(zip(indicators, labels)):
            values = pd.to_numeric(health[indicator], errors="coerce").dropna()
            sns.histplot(values, bins=8, kde=True, color="#52796f", ax=axes[row, 0])
            axes[row, 0].set(xlabel="Percent", ylabel="Districts", title=label.replace("_", " ").title())
            sns.boxplot(x=values, color="#84a98c", ax=axes[row, 1])
            axes[row, 1].set(xlabel="Percent", title="District spread")
        fig.suptitle(f"Selected NFHS-5 district indicators, 2019–21\n{note}", y=1.01, fontsize=11)
        save_figure("nfhs5_indicator_distributions.png")


def chart_enrolment() -> None:
    enrol = load("udise_enrolment_district_2019-20.csv")
    plot = enrol.sort_values("total_enrolment_2019_20")
    plt.figure(figsize=(13, 9))
    sns.barplot(data=plot, x="total_enrolment_2019_20", y=KEY, color="#457b9d")
    plt.xlabel("Reported enrolment across classes, genders, and disjoint school groups")
    plt.ylabel("")
    plt.title("UDISE+ reported enrolment by district, 2019–20")
    save_figure("udise_enrolment_by_district_2019_20.png")


def chart_relationships() -> tuple[float, float, int]:
    health = load("healthcare_cleaned.csv")
    selected = [column for column in NFHS_INDICATORS.values() if column in health]
    selected = [column for column in selected if pd.to_numeric(health[column], errors="coerce").notna().sum() >= 8]
    labels = {column: label.replace("_", " ").title() for label, column in NFHS_INDICATORS.items()}
    data = health[selected].rename(columns=labels).apply(pd.to_numeric, errors="coerce")
    correlation = data.corr(method="pearson")
    plt.figure(figsize=(8, 6))
    sns.heatmap(correlation, annot=True, fmt=".2f", cmap="vlag", center=0, square=True,
                cbar_kws={"label": "Pearson correlation"})
    plt.title("Correlation among selected NFHS-5 district indicators, 2019–21")
    save_figure("nfhs5_indicator_correlation.png")

    x_name = NFHS_INDICATORS["stunting"]
    y_name = NFHS_INDICATORS["underweight"]
    x = pd.to_numeric(health[x_name], errors="coerce")
    y = pd.to_numeric(health[y_name], errors="coerce")
    valid = x.notna() & y.notna()
    rho, p_value = spearmanr(x[valid], y[valid])
    plt.figure(figsize=(8, 6))
    sns.scatterplot(x=x[valid], y=y[valid], s=45, alpha=0.8, color="#264653")
    plt.xlabel("Children under five who are stunted (%)")
    plt.ylabel("Children under five who are underweight (%)")
    plt.title(f"NFHS-5 district association (Spearman ρ={rho:.2f}, n={int(valid.sum())})")
    plt.text(0.01, -0.2, "Exploratory association only; it does not establish causation.", transform=plt.gca().transAxes)
    save_figure("nfhs5_stunting_underweight_scatter.png")
    return float(rho), float(p_value), int(valid.sum())


def chart_outliers() -> None:
    outliers = load("outlier_report.csv", REPORTS)
    counts = outliers.groupby("dataset").size().sort_values()
    plt.figure(figsize=(11, 5))
    sns.barplot(x=counts.values, y=counts.index, color="#d9a441")
    plt.xlabel("IQR flags retained for review")
    plt.ylabel("")
    plt.title("District-level IQR flags by source dataset")
    save_figure("iqr_flags_by_dataset.png")


def write_summary(profiles: pd.DataFrame, rho: float, p_value: float, n: int) -> None:
    education = load("education_cleaned.csv")
    health = load("healthcare_cleaned.csv")
    quality = load("data_quality_report.csv")
    coverage = load("district_coverage_summary.csv", REPORTS)
    outliers = load("outlier_report.csv", REPORTS)
    census_coverage = coverage.loc[coverage["dataset"].eq("census_2011_gujarat_district_population_area.csv")].iloc[0]

    smart = (
        pd.to_numeric(education["schools_with_smart_classrooms"], errors="coerce")
        .div(pd.to_numeric(education["total_government_schools"], errors="coerce"))
        .mul(100)
    )
    smart.index = education[KEY]
    smart_valid = smart.dropna()
    rhs = pd.to_numeric(health.set_index(KEY)["rhs_public_health_facilities_total"], errors="coerce").dropna()
    aam = pd.to_numeric(health.set_index(KEY)["aam_operational_aam_count"], errors="coerce").dropna()
    def low_high(values: pd.Series) -> tuple[object, object]:
        return values.idxmin(), values.idxmax()
    smart_low, smart_high = low_high(smart_valid)
    rhs_low, rhs_high = low_high(rhs)
    aam_low, aam_high = low_high(aam)
    hdi_sc = pd.to_numeric(health["hdi_sc_rural_2024_25"], errors="coerce")
    hdi_phc = pd.to_numeric(health["hdi_phc_rural_2024_25"], errors="coerce")
    hdi_chc = pd.to_numeric(health["hdi_chc_rural_2024_25"], errors="coerce")
    hdi_valid = hdi_sc.notna() & hdi_phc.notna() & hdi_chc.notna()
    health_summary = []
    for label, column in NFHS_INDICATORS.items():
        values = pd.to_numeric(health[column], errors="coerce")
        health_summary.append((label.replace("_", " "), int(values.notna().sum()), float(values.mean()), float(values.min()), float(values.max())))
    p_display = "p<0.001" if p_value < 0.001 else f"p={p_value:.3f}"

    lines = [
        "# Nirmanastra Exploratory Data Analysis",
        "",
        "## Scope and method",
        "",
        f"EDA uses the collected Gujarat education and healthcare sources, harmonized to the current {CURRENT_DISTRICT_COUNT}-district geography. Connectivity measures are excluded as requested. PGI-D is retained in raw and validation files but excluded from analysis because it includes a digital-learning domain. No predictive model, clustering, production dashboard, or composite infrastructure score was built.",
        "Education and healthcare profile files retain a separate reference year/date beside each source. The Census 2011 baseline remains on historical boundaries and is not merged into current-district comparisons.",
        "",
        "## Dataset coverage",
        "",
        f"The inventory contains {len(profiles)} raw source CSVs. Current education and healthcare profiles each contain {len(education)} districts. Legacy education, RHS, AAM, and NFHS-5 sources have at most 32 directly matched districts because the old Banaskantha geography predates the Vav-Tharad split; unmatched values remain missing. UDISE+ infrastructure has complete source coverage in 2015–16, 2018–19, and 2019–20 across 33 pre-split districts, with 32 current matches.",
        f"Census 2011 has {int(census_coverage['current_master_districts_matched_by_name'])} direct current-district matches and {int(census_coverage['unmatched_source_district_count'])} historical boundary-ambiguous districts. No 2011 totals were allocated to current districts.",
        "",
        "## Education observations",
        "",
        f"For 2021–22, the median smart-classroom share among the {len(smart_valid)} matched districts with values is {smart_valid.median():.1f}%; the district range is {smart_valid.min():.1f}% ({smart_low}) to {smart_valid.max():.1f}% ({smart_high}). These are raw facility coverage shares, not adequacy ratings.",
        f"The 2019–20 UDISE+ district aggregates contain values for {int(pd.to_numeric(education['total_enrolment_2019_20'], errors='coerce').notna().sum())} current districts. They report {int(pd.to_numeric(education['total_enrolment_2019_20'], errors='coerce').sum()):,} enrolments across the extracted grade, gender, school-management, location, school-category, and social-category partitions. The totals are not adjusted for school-age population.",
        "",
        "## Healthcare observations",
        "",
        f"Rural Health Statistics reports a median of {rhs.median():.0f} public rural health facilities across {len(rhs)} matched districts on 31 March 2020, ranging from {rhs.min():.0f} ({rhs_low}) to {rhs.max():.0f} ({rhs_high}). This excludes private facilities and says nothing about beds or staffing.",
        f"The AAM district extract reports a median of {aam.median():.0f} operational facilities across {len(aam)} matched districts on 12 August 2024, ranging from {aam.min():.0f} ({aam_low}) to {aam.max():.0f} ({aam_high}). Counts are not population-adjusted.",
        f"The Ministry's 2024–25 draft Health Dynamics table has rural sub-centre, PHC, and CHC counts for {int(hdi_valid.sum())} currently matched districts. Across those districts, rural sub-centres range from {hdi_sc[hdi_valid].min():.0f} to {hdi_sc[hdi_valid].max():.0f}, rural PHCs from {hdi_phc[hdi_valid].min():.0f} to {hdi_phc[hdi_valid].max():.0f}, and rural CHCs from {hdi_chc[hdi_valid].min():.0f} to {hdi_chc[hdi_valid].max():.0f}. The report is labeled draft and the Gujarat table predates the district split, so these figures are provisional and old Banaskantha is not allocated.",
        "The NFHS-5 district factsheet is a survey of health outcomes and service coverage, not a facility-capacity dataset. Invalid negative percentages were set to missing in the healthcare analysis copy; raw values remain in source files and the invalid-value report.",
        "",
        "### Selected NFHS-5 indicators",
        "",
        "| Indicator | Valid districts | Mean (%) | Min (%) | Max (%) |",
        "|---|---:|---:|---:|---:|",
    ]
    for label, count, mean, low, high in health_summary:
        lines.append(f"| {label} | {count} | {mean:.1f} | {low:.1f} | {high:.1f} |")
    lines.extend([
        "",
        "## Relationships",
        "",
        f"Across {n} districts, the Spearman correlation between NFHS-5 child stunting and underweight prevalence is {rho:.2f} (descriptive; {p_display}). The indicators are related health outcomes from the same survey. This association does not establish causation.",
        "No cross-sector causal claims are made. Counts from different years or with different denominators are not treated as directly comparable.",
        "",
        "## Data quality and limits",
        "",
        f"The quality audit recorded {int(quality['missing_cells'].sum()):,} missing cells across the raw tables, including literal UDISE+ `NA` markers. It recorded {len(outliers)} IQR flags; they remain in the data and require contextual review.",
        f"The current district master includes Vav-Tharad, created from Banaskantha effective 2025-10-02; its LGD code is not present in the collected LGD snapshot. Historical Banaskantha records are not divided between the current districts. Census 2011 cannot supply a consistent current-district population denominator for all {CURRENT_DISTRICT_COUNT} districts.",
        "The source-level numeric summaries omit source cells flagged in the invalid-value report; raw files and audit values remain available. The source-year, missing-value, duplicate, invalid-value, outlier, district-matching, and coverage reports preserve the detailed audit trail. See `reports/data_gaps.csv` for indicators not available at district level.",
        "",
        "## Figures",
        "",
        "Figures are saved in `reports/figures/`. Each title or caption includes the relevant reference period. Category frequencies count source rows, not students or schools.",
        "",
        "## Next methodological boundary",
        "",
        "Population-adjusted health-facility rates are omitted because the population baseline is Census 2011 and its district boundaries do not map cleanly to all current districts. Beds and health personnel are not compared because no verified district-level Gujarat series was found in the collected sources. NFHS-6 district fact sheets were located, but the IIPS public guest-download form requests personal details; no details were supplied or entered.",
    ])
    (REPORTS / "eda_summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> None:
    FIGURES.mkdir(parents=True, exist_ok=True)
    sns.set_theme(style="whitegrid", context="notebook", font_scale=0.9)
    profiles, descriptive, categories = source_profiles()
    chart_missingness(profiles)
    chart_udise_coverage()
    chart_education()
    chart_healthcare()
    chart_enrolment()
    chart_outliers()
    rho, p_value, n = chart_relationships()
    write_summary(profiles, rho, p_value, n)
    print(f"Profiled {len(profiles)} source datasets and {len(descriptive)} numeric variables.")
    print(f"Saved {len(list(FIGURES.glob('*.png')))} figures to reports/figures.")
    print(f"Saved {len(categories)} category frequency rows and reports/eda_summary.md.")


if __name__ == "__main__":
    main()
