"""Nirmanastra's local, source-aware district intelligence dashboard."""

from __future__ import annotations

import json
import re
from pathlib import Path

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import streamlit as st
from scripts.ml_alert_detection import (
    AlertModelError,
    education_input,
    healthcare_input,
    run_alert_model,
)


ROOT = Path(__file__).resolve().parent
PROCESSED = ROOT / "data" / "processed"
RAW = ROOT / "data" / "raw"
REPORTS = ROOT / "reports"
MAP_PATH = RAW / "gujarat_district_boundaries_arcgis_2025.geojson"
CURRENT_DISTRICTS = 34
MAP_MATCHED_DISTRICTS = 32

EDUCATION_INDICATORS = [
    ("School buildings", "udise_building_coverage_pct", "higher"),
    ("Functional drinking water", "udise_functional_drinking_water_coverage_pct", "higher"),
    ("Functional electricity", "udise_functional_electricity_coverage_pct", "higher"),
    ("Functional boys' toilets", "udise_functional_boy_toilet_coverage_pct", "higher"),
    ("Functional girls' toilets", "udise_functional_girl_toilet_coverage_pct", "higher"),
    ("Handwashing facility", "udise_handwash_coverage_pct", "higher"),
    ("Library / reading corner / book bank", "udise_library_or_reading_corner_or_book_bank_coverage_pct", "higher"),
    ("Government schools with smart classrooms", "smart_classroom_coverage_pct", "higher"),
    ("Government schools with functional smart classrooms", "functional_smart_classroom_coverage_pct", "higher"),
]

HEALTH_SERVICE_INDICATORS = [
    ("Mothers with 4+ antenatal visits", "nfhs5_mothers_who_had_at_least_4_antenatal_care_visits_for_last_birth_in_the_5_years_before_the_survey", "higher"),
    ("Mothers with first-trimester antenatal check", "nfhs5_mothers_who_had_an_antenatal_check_up_in_the_first_trimester_for_last_birth_in_the_5_years_before_the_survey", "higher"),
    ("Institutional births", "nfhs5_institutional_births_in_the_5_years_before_the_survey", "higher"),
    ("Births in public facilities", "nfhs5_institutional_births_in_public_facility_in_the_5_years_before_the_survey", "higher"),
    ("Mothers receiving timely postnatal care", "nfhs5_mothers_who_received_postnatal_care_from_a_doctor_nurse_lhv_anm_midwife_other_health_personnel_within_2_days_of_delivery_for_last_birth_in_the_5_years_before_the_survey", "higher"),
    ("Children fully vaccinated (12–23 months)", "nfhs5_children_age_12_23_months_fully_vaccinated_based_on_information_from_either_vaccination_card_or_mother_s_recall11", "higher"),
    ("Households covered by health insurance", "nfhs5_households_with_any_usual_member_covered_under_a_health_insurance_financing_scheme", "higher"),
]

HEALTH_OUTCOME_INDICATORS = [
    ("Child stunting (under 5)", "nfhs5_children_under_5_years_who_are_stunted_height_for_age_18", "lower"),
    ("Child wasting (under 5)", "nfhs5_children_under_5_years_who_are_wasted_weight_for_height_18", "lower"),
    ("Child severe wasting (under 5)", "nfhs5_children_under_5_years_who_are_severely_wasted_weight_for_height_19", "lower"),
    ("Child underweight (under 5)", "nfhs5_children_under_5_years_who_are_underweight_weight_for_age_18", "lower"),
    ("Child anaemia (6–59 months)", "nfhs5_children_age_6_59_months_who_are_anaemic_11_0_g_dl_22", "lower"),
]

EDUCATION_PCA_COLUMNS = [
    "udise_building_coverage_pct",
    "udise_functional_drinking_water_coverage_pct",
    "udise_functional_electricity_coverage_pct",
    "udise_functional_boy_toilet_coverage_pct",
    "udise_functional_girl_toilet_coverage_pct",
    "udise_handwash_coverage_pct",
    "udise_library_or_reading_corner_or_book_bank_coverage_pct",
]

HIDDEN_TERMS = ("internet", "connectivity", "digital_learning")
PALETTE = {
    "navy": "#172b43",
    "blue": "#285f9e",
    "teal": "#17766f",
    "gold": "#a95112",
    "red": "#a33632",
    "muted": "#52657a",
    "line": "#d3dce8",
    "canvas": "#f5f7fb",
    "white": "#ffffff",
    "missing": "#64748b",
}
HIGHER_IS_BETTER_SCALE = ["#a33d35", "#d98435", "#f0d77f", "#78b49a", "#17766f"]
LOWER_IS_BETTER_SCALE = list(reversed(HIGHER_IS_BETTER_SCALE))

SCHOOL_GAP_INDICATORS = [
    ("School building", "udise_building_2019_20", "udise_building_coverage_pct", "UDISE+ · 2019–20"),
    ("Functional drinking water", "udise_functional_drinking_water_2019_20", "udise_functional_drinking_water_coverage_pct", "UDISE+ · 2019–20"),
    ("Functional electricity", "udise_functional_electricity_2019_20", "udise_functional_electricity_coverage_pct", "UDISE+ · 2019–20"),
    ("Functional boys' toilet", "udise_functional_boy_toilet_2019_20", "udise_functional_boy_toilet_coverage_pct", "UDISE+ · 2019–20"),
    ("Functional girls' toilet", "udise_functional_girl_toilet_2019_20", "udise_functional_girl_toilet_coverage_pct", "UDISE+ · 2019–20"),
    ("Handwashing facility", "udise_handwash_2019_20", "udise_handwash_coverage_pct", "UDISE+ · 2019–20"),
    ("Library / reading corner / book bank", "udise_library_or_reading_corner_or_book_bank_2019_20", "udise_library_or_reading_corner_or_book_bank_coverage_pct", "UDISE+ · 2019–20"),
    ("Smart classroom", "schools_with_smart_classrooms", "smart_classroom_coverage_pct", "Government schools · 2021–22"),
    ("Functional smart classroom", "schools_with_functional_smart_classrooms", "functional_smart_classroom_coverage_pct", "Government schools · 2021–22"),
]

HEALTH_FACILITY_INDICATORS = [
    ("Rural sub-centres", "hdi_sc_rural_2024_25"),
    ("Urban sub-centres", "hdi_sc_urban_2024_25"),
    ("Rural primary health centres (PHCs)", "hdi_phc_rural_2024_25"),
    ("Urban primary health centres (PHCs)", "hdi_phc_urban_2024_25"),
    ("Rural community health centres (CHCs)", "hdi_chc_rural_2024_25"),
    ("Urban community health centres (CHCs)", "hdi_chc_urban_2024_25"),
    ("Standalone sub-divisional hospitals", "hdi_standalone_sdh_2024_25"),
    ("Standalone district hospitals", "hdi_standalone_dh_2024_25"),
    ("District hospitals functioning as medical colleges", "hdi_dh_functioning_as_medical_college_2024_25"),
    ("Sub-divisional hospitals functioning as medical colleges", "hdi_sdh_functioning_as_medical_college_2024_25"),
    ("Standalone medical colleges", "hdi_standalone_medical_college_2024_25"),
    ("Operational Ayushman Arogya Mandirs", "aam_operational_aam_count"),
]


st.set_page_config(
    page_title="Nirmanastra | District Intelligence",
    page_icon="🧭",
    layout="wide",
    initial_sidebar_state="expanded",
)


st.markdown(
    """
    <style>
      :root { --ink:#172b43; --muted:#52657a; --line:#d3dce8; --blue:#285f9e; }
      .stApp { background:#f5f7fb; color:var(--ink); }
      [data-testid="stSidebar"] { background:#172b43; }
      [data-testid="stSidebar"] :is(p,span,label,div,h1,h2,h3) { color:#f2f6fb; }
      [data-testid="stSidebar"] [data-testid="stRadio"] label { padding:0.32rem 0; }
      [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color:#d8e3ef; }
      .hero { padding:1.15rem 1.4rem; border-radius:18px; color:#fff;
        background:linear-gradient(120deg,#172b43 0%,#285277 58%,#176b70 100%);
        margin:0.2rem 0 1rem 0; }
      .hero h1 { color:#fff; margin:0; font-size:2rem; }
      .hero p { color:#f0f5fb; margin:0.35rem 0 0 0; font-size:1rem; }
      .section-kicker { color:#285f9e; font-size:0.76rem; font-weight:700;
        letter-spacing:0.12em; text-transform:uppercase; margin-bottom:0.15rem; }
      .small-note { color:#52657a; font-size:0.9rem; }
      div[data-testid="stMetric"] { background:#fff; border:1px solid #d3dce8;
        padding:0.9rem 1rem; border-radius:14px; box-shadow:0 3px 12px rgba(20,41,67,.04); }
      div[data-testid="stMetricLabel"] { color:#52657a; }
      div[data-testid="stMetricLabel"], div[data-testid="stMetricLabel"] * { opacity:1 !important; }
      div[data-testid="stMetricValue"] { color:#172b43; }
      div[data-testid="stAlert"] { border-radius:12px; }
      h1,h2,h3,h4,p,li,label { color:#172b43; }
      [data-testid="stCaptionContainer"],
      [data-testid="stCaptionContainer"] p,
      [data-testid="stCaptionContainer"] span { color:#35465b !important; opacity:1 !important; }
      [data-testid="stDataFrame"] { border:1px solid #d3dce8; border-radius:8px; }
      [data-testid="stSelectbox"] input, [data-testid="stTextInput"] input,
      [data-testid="stMultiSelect"] input { color:#172b43; }
      .stButton > button, .stDownloadButton > button { color:#fff; background:#176b79; border:1px solid #125a66; }
      .stButton > button:hover, .stDownloadButton > button:hover { color:#fff; background:#125a66; border-color:#125a66; }
      a { color:#285f9e; }
    </style>
    """,
    unsafe_allow_html=True,
)


@st.cache_data(show_spinner=False)
def load_csv(relative_path: str) -> pd.DataFrame:
    return pd.read_csv(ROOT / relative_path, low_memory=False)


@st.cache_data(show_spinner=False)
def load_geojson() -> dict | None:
    if not MAP_PATH.exists():
        return None
    geo = json.loads(MAP_PATH.read_text(encoding="utf-8"))
    aliases = {
        "ahmadabad": "ahmedabad",
        "dohad": "dahod",
        "dang": "dangs",
    }
    for feature in geo.get("features", []):
        props = feature.setdefault("properties", {})
        source_name = str(props.get("NAME", ""))
        normalized = re.sub(r"[^a-z0-9]", "", source_name.casefold())
        if normalized == "banaskantha":
            props["dashboard_key"] = "__legacy_banaskantha__"
            props["dashboard_name"] = "Pre-split Banas Kantha (two current districts)"
        else:
            props["dashboard_key"] = aliases.get(normalized, normalized)
            props["dashboard_name"] = source_name
    return geo


@st.cache_data(show_spinner=False)
def get_tables() -> dict[str, pd.DataFrame]:
    paths = {
        "master": "data/processed/district_master.csv",
        "education": "data/processed/education_cleaned.csv",
        "health": "data/processed/healthcare_cleaned.csv",
        "features": "data/processed/district_features.csv",
        "feature_dictionary": "data/processed/feature_dictionary.csv",
        "quality": "data/processed/data_quality_report.csv",
        "coverage": "reports/district_coverage_summary.csv",
        "outliers": "reports/outlier_report.csv",
        "invalid": "reports/invalid_value_report.csv",
        "missing": "reports/missing_value_summary.csv",
        "gaps": "reports/data_gaps.csv",
        "inventory": "data_inventory.csv",
        "roads_partial": "data/raw/gujarat_dggi_road_density_2023_reported_top3.csv",
    }
    return {name: load_csv(path) for name, path in paths.items()}


def normalize_name(value: object) -> str:
    return re.sub(r"[^a-z0-9]", "", str(value).casefold())


def hidden_column(column: object) -> bool:
    name = str(column).casefold()
    return any(term in name for term in HIDDEN_TERMS)


def money_or_number(value: object, *, percent: bool = False) -> str:
    if pd.isna(value):
        return "Not available"
    try:
        numeric = float(value)
    except (TypeError, ValueError):
        return str(value)
    if percent:
        return f"{numeric:,.1f}%"
    return f"{numeric:,.0f}"


def period_for(column: str) -> str:
    if column.startswith("udise_") or "2019_20" in column:
        return "UDISE+ · 2019–20"
    if column.startswith("nfhs5_"):
        return "NFHS-5 · 2019–21"
    if column.startswith("hdi_"):
        return "Health Dynamics · 2024–25 draft"
    if column.startswith("rhs_"):
        return "Rural Health Statistics · 31 Mar 2020"
    if column.startswith("aam_"):
        return "AAM operational list · 12 Aug 2024"
    if "smart_classroom" in column or column.startswith("total_government_schools"):
        return "Government schools · 2021–22"
    return "See source period in the district profile"


def humanize(column: str) -> str:
    labels = {
        "district_name_standardized": "District",
        "district_code": "LGD district code",
        "dataset": "Source dataset",
        "dataset_name": "Source dataset",
        "gujarat_dggi_road_density_2023": "Gujarat DGGI road-density extract · 2023 (partial)",
        "topic": "Data gap area",
        "reason": "Why data are missing",
        "implication": "Dashboard treatment",
        "download_date": "Retrieved date",
        "download_and_verification_status": "Retrieval and verification",
        "sector": "Sector",
        "column": "Indicator",
        "value": "Reported value",
        "missing_cells": "Missing cells",
        "invalid_cells": "Invalid cells",
        "missing_pct": "Missing (%)",
        "file_name": "Project file",
        "file_format": "File format",
        "source_organization": "Source organization",
        "source_url": "Source link",
        "reference_year_or_period": "Source period",
        "geographic_level": "Geographic level",
        "geographic_coverage": "Geographic coverage",
        "units_and_definitions": "Units and definitions",
        "known_limitations": "Known limitations",
        "dashboard_use": "Dashboard use",
        "district": "District",
        "road_length_km_per_100_sq_km": "Road length per 100 km²",
        "report_summary_position": "Position in report summary",
        "source_year": "Source year",
        "metric": "Measure",
        "total_government_schools": "Government schools",
        "udise_total_number_of_schools_2019_20": "Schools in UDISE+ source",
        "total_government_schools": "Government schools",
        "schools_with_smart_classrooms": "Schools with smart classrooms",
        "schools_with_functional_smart_classrooms": "Schools with functional smart classrooms",
        "total_enrolment_2019_20": "Reported enrolment",
        "total_boys_enrolled_2019_20": "Boys enrolled",
        "total_girls_enrolled_2019_20": "Girls enrolled",
        "rhs_public_health_facilities_total": "RHS public rural facility total",
        "aam_operational_aam_count": "Operational Ayushman Arogya Mandirs",
        "hdi_sc_rural_2024_25": "Functional rural sub-centres (draft)",
        "hdi_sc_urban_2024_25": "Functional urban sub-centres (draft)",
        "hdi_phc_rural_2024_25": "Functional rural PHCs (draft)",
        "hdi_phc_urban_2024_25": "Functional urban PHCs (draft)",
        "hdi_chc_rural_2024_25": "Functional rural CHCs (draft)",
        "hdi_chc_urban_2024_25": "Functional urban CHCs (draft)",
        "hdi_standalone_sdh_2024_25": "Standalone sub-divisional hospitals (draft)",
        "hdi_standalone_dh_2024_25": "Standalone district hospitals (draft)",
        "hdi_dh_functioning_as_medical_college_2024_25": "District hospitals functioning as medical colleges (draft)",
        "hdi_sdh_functioning_as_medical_college_2024_25": "Sub-divisional hospitals functioning as medical colleges (draft)",
        "hdi_standalone_medical_college_2024_25": "Standalone medical colleges (draft)",
        "smart_classroom_coverage_pct": "Government schools with smart classrooms",
        "functional_smart_classroom_coverage_pct": "Government schools with functional smart classrooms",
        "udise_building_coverage_pct": "Schools with a building",
        "udise_functional_drinking_water_coverage_pct": "Schools with functional drinking water",
        "udise_functional_electricity_coverage_pct": "Schools with functional electricity",
        "udise_functional_boy_toilet_coverage_pct": "Schools with functional boys' toilets",
        "udise_functional_girl_toilet_coverage_pct": "Schools with functional girls' toilets",
        "udise_handwash_coverage_pct": "Schools with handwashing facilities",
        "udise_library_or_reading_corner_or_book_bank_coverage_pct": "Schools with library / reading corner / book bank",
        "udise_functional_toilet_facility_coverage_pct": "Schools with functional toilet facilities",
        "udise_functional_toilet_and_urinal_coverage_pct": "Schools with functional toilets and urinals",
        "rhs_sub_centres": "Rural sub-centres · RHS 2020",
        "rhs_primary_health_centres": "Rural primary health centres · RHS 2020",
        "rhs_community_health_centres": "Rural community health centres · RHS 2020",
        "rhs_sub_divisional_hospitals": "Rural sub-divisional hospitals · RHS 2020",
        "rhs_district_hospitals": "Rural district hospitals · RHS 2020",
        "rhs_public_health_facilities_total": "Rural public health facilities · RHS 2020",
        "aam_operational_aam_count": "Operational Ayushman Arogya Mandirs · 2024",
        "period": "Source period",
        "indicator": "Indicator",
        "coverage_pct": "Coverage (%)",
        "coverage": "Coverage (%)",
        "schools_with_facility": "Schools reporting facility",
        "schools_without_facility": "Schools without reported facility",
        "school_total": "Schools in source",
        "median_coverage_pct": "Gujarat median coverage (%)",
        "gap_vs_median_pp": "Difference vs median (pp)",
        "status": "Comparison",
    }
    if column in labels:
        return labels[column]
    curated_indicators = {
        indicator_column: label
        for label, indicator_column, _ in [*HEALTH_SERVICE_INDICATORS, *HEALTH_OUTCOME_INDICATORS]
    }
    if column in curated_indicators:
        return curated_indicators[column]
    name = column
    for prefix in ("nfhs5_", "hdi_", "rhs_", "aam_", "udise_"):
        name = name.removeprefix(prefix)
    name = re.sub(r"_coverage_pct$|_share_of_rhs_facilities_pct$|_2019_20$|_2024_25$|_pct$", "", name)
    name = re.sub(r"_+", " ", name).strip()
    name = name.replace("phc", "PHC").replace("chc", "CHC").replace("aam", "AAM")
    name = name.replace("nfhs5", "NFHS-5").replace("udise", "UDISE+").replace("hdi", "Health Dynamics")
    return name[:1].upper() + name[1:]


def friendly_table(frame: pd.DataFrame) -> pd.DataFrame:
    view = frame.copy()
    for column in ("column", "indicator", "dataset", "dataset_name"):
        if column in view.columns:
            view[column] = view[column].astype(str).map(humanize)
    if "district_name_standardized" in view.columns:
        view["district_name_standardized"] = view["district_name_standardized"].fillna("Not matched")
    view.columns = [humanize(str(column)) for column in view.columns]
    return view


def style_figure(fig: go.Figure, *, height: int | None = None) -> go.Figure:
    fig.update_layout(
        font={"family": "Segoe UI, Arial, sans-serif", "size": 12, "color": PALETTE["navy"]},
        paper_bgcolor=PALETTE["white"],
        plot_bgcolor=PALETTE["white"],
        legend={"font": {"color": PALETTE["navy"]}},
    )
    fig.update_xaxes(
        color=PALETTE["navy"],
        tickfont={"color": PALETTE["navy"]},
        title_font={"color": PALETTE["navy"]},
        gridcolor="#e4eaf1",
        zerolinecolor="#aebaca",
    )
    fig.update_yaxes(
        color=PALETTE["navy"],
        tickfont={"color": PALETTE["navy"]},
        title_font={"color": PALETTE["navy"]},
        gridcolor="#e4eaf1",
        zerolinecolor="#aebaca",
    )
    if height is not None:
        fig.update_layout(height=height)
    return fig


def style_status_column(frame: pd.DataFrame, column: str = "Comparison") -> pd.io.formats.style.Styler:
    def status_css(value: object) -> str:
        label = str(value).casefold()
        if "0 reported" in label:
            return "background-color:#fde8e7;color:#8b1e1e;font-weight:600"
        if "below" in label or "review" in label:
            return "background-color:#fff1e6;color:#7c2d12;font-weight:600"
        if "at or above" in label or "at/above" in label or "above zero-only" in label or "favorable direction" in label:
            return "background-color:#e1f4ec;color:#115e48;font-weight:600"
        if "1+ reported" in label:
            return "background-color:#e1f4ec;color:#115e48;font-weight:600"
        if re.fullmatch(r"[1-9][0-9,]* reported", label):
            return "background-color:#e1f4ec;color:#115e48;font-weight:600"
        return "background-color:#eef2f6;color:#475569"

    return frame.style.map(status_css, subset=[column])


def current_profile(tables: dict[str, pd.DataFrame]) -> pd.DataFrame:
    return tables["education"].merge(
        tables["health"].drop(columns=["district_code"], errors="ignore"),
        on="district_name_standardized",
        how="left",
        validate="one_to_one",
        suffixes=("_education", "_health"),
    )


def render_hero(eyebrow: str, title: str, description: str) -> None:
    st.markdown(
        f'<div class="hero"><div class="section-kicker" style="color:#b9d6f7">{eyebrow}</div>'
        f"<h1>{title}</h1><p>{description}</p></div>",
        unsafe_allow_html=True,
    )


def render_map(
    values: pd.Series,
    *,
    title: str,
    color_title: str,
    colorscale: str | list = HIGHER_IS_BETTER_SCALE,
) -> go.Figure | None:
    geo = load_geojson()
    if geo is None:
        return None
    norm_values = {normalize_name(name): value for name, value in values.items() if pd.notna(value)}
    aliases = {"ahmadabad": "ahmedabad", "dohad": "dahod", "dang": "dangs"}
    locations: list[str] = []
    z_values: list[float] = []
    hover_names: list[str] = []
    for feature in geo.get("features", []):
        props = feature["properties"]
        key = props.get("dashboard_key")
        if key == "__legacy_banaskantha__":
            continue
        key = aliases.get(str(key), str(key))
        value = norm_values.get(key)
        if value is None or pd.isna(value):
            continue
        locations.append(key)
        z_values.append(float(value))
        hover_names.append(str(props.get("dashboard_name", key)))
    if not locations:
        return None

    fig = go.Figure()
    fig.add_trace(go.Choropleth(
        geojson=geo,
        locations=locations,
        z=z_values,
        text=hover_names,
        featureidkey="properties.dashboard_key",
        colorscale=colorscale,
        colorbar={"title": color_title, "thickness": 12, "len": 0.72},
        marker={"line": {"color": "#ffffff", "width": 0.8}},
        hovertemplate="<b>%{text}</b><br>Value: %{z:,.1f}<extra></extra>",
        name="Matched current districts",
    ))
    fig.add_trace(go.Choropleth(
        geojson=geo,
        locations=["__legacy_banaskantha__"],
        z=[0],
        text=["Pre-split Banas Kantha: Banaskantha + Vav-Tharad area"],
        featureidkey="properties.dashboard_key",
        colorscale=[[0, "#d8e0ea"], [1, "#d8e0ea"]],
        zmin=0,
        zmax=1,
        showscale=False,
        marker={"line": {"color": "#ffffff", "width": 0.8}},
        hovertemplate="<b>%{text}</b><br>No current-boundary indicator value is assigned.<extra></extra>",
        name="Historical boundary, unassigned",
    ))
    fig.update_geos(
        fitbounds="locations",
        visible=False,
        projection_type="mercator",
        bgcolor="rgba(0,0,0,0)",
    )
    fig.update_layout(
        title={"text": title, "x": 0.02, "xanchor": "left", "font": {"size": 16, "color": PALETTE["navy"]}},
        margin={"l": 0, "r": 0, "t": 48, "b": 0},
        height=440,
        paper_bgcolor=PALETTE["white"],
        plot_bgcolor=PALETTE["white"],
        legend={"orientation": "h", "y": -0.06, "x": 0.02, "font": {"size": 10}},
        font={"family": "Segoe UI, Arial, sans-serif", "color": PALETTE["navy"]},
    )
    return fig


def render_home(tables: dict[str, pd.DataFrame]) -> None:
    education = tables["education"]
    features = tables["features"]
    health = tables["health"]
    inventory = tables["inventory"]
    latest_health_matches = int(health["hdi_sc_rural_2024_25"].notna().sum())
    latest_education_matches = int(features["udise_functional_drinking_water_coverage_pct"].notna().sum())
    csv_sources = int(inventory["file_format"].astype(str).str.upper().eq("CSV").sum())
    render_hero(
        "Nirmanastra · infrastructure intelligence",
        "Find the signal behind the numbers",
        "Explore district profiles, compare one indicator at a time, and inspect source quality without hiding missing data.",
    )

    metric_columns = st.columns(4)
    metric_columns[0].metric("Current districts", f"{CURRENT_DISTRICTS}", help="The master includes Vav-Tharad, supplemented from the official district administration record.")
    metric_columns[1].metric("Collected CSV sources", f"{csv_sources}", help="Source URLs, years, coverage, and limitations are recorded in the inventory.")
    metric_columns[2].metric("UDISE+ matches", f"{latest_education_matches}/34", help="Districts with a 2019–20 school facility coverage value.")
    metric_columns[3].metric("Medical facility matches", f"{latest_health_matches}/34", help="2024–25 draft Health Dynamics; pre-split Banaskantha is not assigned to either current district.")

    st.info(
        "For a direct answer, open **District needs** and choose school facilities, medical facilities, or roads. "
        "The page shows the district, facility type, reported count or coverage, comparison, and source year."
    )

    map_metric = st.selectbox(
        "Map indicator · school facility coverage, 2019–20",
        options=[(label, col) for label, col, _ in EDUCATION_INDICATORS if col.startswith("udise_")],
        format_func=lambda item: item[0],
        key="home_map_metric",
    )
    value_column = map_metric[1]
    series = features.set_index("district_name_standardized")[value_column]
    map_col, insight_col = st.columns([1.25, 0.75], gap="large")
    with map_col:
        map_fig = render_map(
            series,
            title=f"{map_metric[0]} · matched districts",
            color_title="Coverage (%)",
        )
        if map_fig is None:
            st.warning("Map geometry is unavailable. District tables and charts remain available.")
        else:
            st.plotly_chart(style_figure(map_fig), use_container_width=True, config={"displayModeBar": False})
    with insight_col:
        st.subheader("What this view can tell you")
        values = pd.to_numeric(series, errors="coerce").dropna()
        med = values.median()
        lower = values.idxmin()
        upper = values.idxmax()
        st.metric("Matched districts", f"{len(values)} of 34")
        st.metric("Gujarat median", f"{med:.1f}%")
        st.markdown(
            f"- Lowest reported coverage: **{lower}** ({values.min():.1f}%).\n"
            f"- Highest reported coverage: **{upper}** ({values.max():.1f}%).\n"
            "- These are 2019–20 reports, not a current inspection of school conditions."
        )
        st.caption(
            "The hosted boundary layer has 33 pre-split shapes. The merged Banas Kantha polygon is gray and unassigned; "
            "there is no separate Vav-Tharad polygon in that layer."
        )
        st.caption("Map colors run from lower coverage (red/orange) to higher coverage (teal).")
        st.markdown(
            "[Open the ArcGIS boundary-layer source](https://services7.arcgis.com/KyVYEOdteN9vDcGi/ArcGIS/rest/services/Gujarat_WFL1/FeatureServer/1)"
        )

    st.divider()
    stages = st.columns(3)
    for container, number, title, body in [
        (stages[0], "01–02", "Data layer + quality", "Source inventory, cleaning, coverage, missingness, duplicates, invalid values, and EDA are available."),
        (stages[1], "03–05", "Indicators + patterns", "Compare defensible normalized indicators. PCA is exploratory; a single score and forced clusters are withheld."),
        (stages[2], "06", "Interactive dashboard", "Browse profiles, selected-indicator gaps, the map, source data, and data-quality limits."),
    ]:
        with container:
            st.markdown(f'<div class="section-kicker">{number}</div>', unsafe_allow_html=True)
            st.subheader(title)
            st.write(body)


def school_gap_rows(features: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for label, count_column, coverage_column, period in SCHOOL_GAP_INDICATORS:
        denominator_column = (
            "udise_total_number_of_schools_2019_20"
            if period.startswith("UDISE+")
            else "total_government_schools"
        )
        denominator = pd.to_numeric(features[denominator_column], errors="coerce")
        present = pd.to_numeric(features[count_column], errors="coerce")
        coverage = pd.to_numeric(features[coverage_column], errors="coerce")
        if coverage.isna().all():
            coverage = present.div(denominator.where(denominator.gt(0))).mul(100)
        median = float(coverage.median()) if coverage.notna().any() else np.nan
        for index, district in features["district_name_standardized"].items():
            total = denominator.loc[index]
            count = present.loc[index]
            percent = coverage.loc[index]
            if pd.isna(total) or pd.isna(count) or total <= 0 or pd.isna(percent):
                status = "Not matched to this source"
                without = np.nan
            else:
                status = "Below Gujarat median" if percent < median else "At or above Gujarat median"
                without = max(float(total) - float(count), 0)
            rows.append({
                "district": district,
                "indicator": label,
                "schools_with_facility": count,
                "schools_without_facility": without,
                "school_total": total,
                "coverage_pct": percent,
                "median_coverage_pct": median,
                "gap_vs_median_pp": percent - median if pd.notna(percent) else np.nan,
                "status": status,
                "period": period,
            })
    return pd.DataFrame(rows)


def health_facility_rows(health: pd.DataFrame) -> pd.DataFrame:
    rows: list[dict[str, object]] = []
    for label, column in HEALTH_FACILITY_INDICATORS:
        values = pd.to_numeric(health[column], errors="coerce")
        period = "AAM operational list · 12 Aug 2024" if column.startswith("aam_") else "Health Dynamics · 2024–25 draft"
        for index, district in health["district_name_standardized"].items():
            value = values.loc[index]
            if pd.isna(value):
                status = "Not matched to source"
            elif value == 0:
                status = "0 reported in this category"
            else:
                status = "1+ reported in this category"
            rows.append({
                "district": district,
                "indicator": label,
                "reported_facilities": value,
                "status": status,
                "period": period,
            })
    return pd.DataFrame(rows)


def render_gap_finder(tables: dict[str, pd.DataFrame]) -> None:
    render_hero(
        "District needs · start here",
        "See which facility needs a closer look",
        "Choose a sector, district, and facility. The tables show reported counts, coverage, the comparison reference, and source year in plain language.",
    )
    st.info(
        "A below-median result is a comparison signal, not a service standard. Missing source values are shown as not matched, never as zero. "
        "Facility counts are not adjusted for population or area."
    )

    schools_tab, health_tab, roads_tab = st.tabs(["School facilities", "Medical facilities", "Roads & infrastructure"])

    with schools_tab:
        st.subheader("School facilities by district")
        st.caption("Coverage is the share of source-listed schools reporting each facility. “Schools without reported facility” is the difference between the source total and reported count.")
        all_school_rows = school_gap_rows(tables["features"])
        district_options = ["All districts", *sorted(tables["features"]["district_name_standardized"].dropna().unique())]
        indicator_options = [
            "Core school facilities · UDISE+ 2019–20",
            "Smart classroom measures · 2021–22",
            "All school measures",
            *[row[0] for row in SCHOOL_GAP_INDICATORS],
        ]
        filter_cols = st.columns([1, 1])
        selected_district = filter_cols[0].selectbox("District", district_options, key="needs_school_district")
        selected_indicator = filter_cols[1].selectbox("Facility group or type", indicator_options, key="needs_school_indicator")
        school_rows = all_school_rows.copy()
        if selected_district != "All districts":
            school_rows = school_rows.loc[school_rows["district"].eq(selected_district)]
        if selected_indicator == "Core school facilities · UDISE+ 2019–20":
            school_rows = school_rows.loc[school_rows["period"].str.startswith("UDISE+")]
        elif selected_indicator == "Smart classroom measures · 2021–22":
            school_rows = school_rows.loc[school_rows["indicator"].str.contains("smart classroom", case=False)]
        elif selected_indicator != "All school measures" and selected_indicator in {row[0] for row in SCHOOL_GAP_INDICATORS}:
            school_rows = school_rows.loc[school_rows["indicator"].eq(selected_indicator)]
        school_rows = school_rows.sort_values(
            ["gap_vs_median_pp", "district"], ascending=[True, True], na_position="last"
        )
        valid_school_rows = school_rows["coverage_pct"].notna().sum()
        below_school_rows = school_rows["status"].eq("Below Gujarat median").sum()
        school_metrics = st.columns(3)
        school_metrics[0].metric("District–facility rows shown", f"{len(school_rows):,}")
        school_metrics[1].metric("Matched comparisons", f"{valid_school_rows:,}")
        school_metrics[2].metric("Below-median comparisons", f"{below_school_rows:,}")

        if selected_indicator in {row[0] for row in SCHOOL_GAP_INDICATORS}:
            chart_data = school_rows.dropna(subset=["coverage_pct"]).sort_values("coverage_pct")
            if not chart_data.empty:
                fig = px.bar(
                    chart_data,
                    x="coverage_pct",
                    y="district",
                    orientation="h",
                    color="status",
                    text=chart_data["coverage_pct"].map(lambda value: f"{value:.1f}%"),
                    color_discrete_map={
                        "Below Gujarat median": "#a95112",
                        "At or above Gujarat median": "#17766f",
                    },
                    labels={"coverage_pct": "Schools reporting this facility (%)", "district": "", "status": "Comparison"},
                    hover_data={"schools_without_facility": ":,.0f", "median_coverage_pct": ":.1f", "period": True},
                )
                if pd.notna(chart_data["median_coverage_pct"].iloc[0]):
                    fig.add_vline(
                        x=float(chart_data["median_coverage_pct"].iloc[0]),
                        line_dash="dash",
                        line_color=PALETTE["navy"],
                        annotation_text=f"Gujarat median {chart_data['median_coverage_pct'].iloc[0]:.1f}%",
                    )
                fig.update_traces(textposition="outside", cliponaxis=False)
                fig.update_xaxes(range=[max(0, float(chart_data["coverage_pct"].min()) - 5), 105], ticksuffix="%")
                fig.update_layout(margin={"l": 0, "r": 55, "t": 16, "b": 8}, showlegend=False)
                st.plotly_chart(style_figure(fig, height=max(390, 24 * len(chart_data))), use_container_width=True, config={"displayModeBar": False})

        school_view = pd.DataFrame({
            "District": school_rows["district"],
            "School facility / source period": [f"{label} · {period}" for label, period in zip(school_rows["indicator"], school_rows["period"])],
            "Coverage and Gujarat median": [
                f"{coverage:.1f}% · {abs(gap):.1f} points below median" if status == "Below Gujarat median" and pd.notna(coverage) and pd.notna(gap)
                else f"{coverage:.1f}% · at or above median" if status == "At or above Gujarat median" and pd.notna(coverage)
                else "Not matched"
                for coverage, gap, status in zip(school_rows["coverage_pct"], school_rows["gap_vs_median_pp"], school_rows["status"])
            ],
            "Schools without facility / total": [
                f"{without:,.0f} / {total:,.0f}" if pd.notna(without) and pd.notna(total) else "Not matched"
                for without, total in zip(school_rows["schools_without_facility"], school_rows["school_total"])
            ],
        })
        st.dataframe(style_status_column(school_view, "Coverage and Gujarat median"), hide_index=True, use_container_width=True, height=520)
        st.download_button(
            "Download school facility comparison",
            school_view.to_csv(index=False).encode("utf-8-sig"),
            file_name="nirmanastra_school_facility_gaps.csv",
            mime="text/csv",
        )
        st.caption("Source years vary by measure: UDISE+ infrastructure is 2019–20; smart-classroom reporting is 2021–22. Newer districts without source-level matches remain unassigned.")

    with health_tab:
        st.subheader("Medical facilities by district")
        st.caption("The default view lists district–facility categories where the source reports zero. Select one facility type to compare that measure across districts.")
        st.warning("These are source-period counts, not a live facility inventory. Health Dynamics is a 2024–25 draft and predates the Banaskantha split; Ayushman Arogya Mandir counts are from August 2024. Counts are not adjusted for population. A reported zero applies only to that source category and does not prove that the district has no related health service.")
        all_health_rows = health_facility_rows(tables["health"])
        health_district_options = ["All districts", *sorted(tables["health"]["district_name_standardized"].dropna().unique())]
        health_indicator_options = ["All facility types", *[row[0] for row in HEALTH_FACILITY_INDICATORS]]
        result_options = [
            "Zero reported · review first",
            "All source results",
            "Positive counts only",
            "Not matched to source",
        ]
        filter_cols = st.columns([1, 1, 1.35])
        selected_district = filter_cols[0].selectbox("District", health_district_options, key="needs_health_district")
        selected_indicator = filter_cols[1].selectbox("Facility type", health_indicator_options, key="needs_health_indicator")
        selected_result = filter_cols[2].selectbox("Show source results", result_options, key="needs_health_result")
        matching_rows = all_health_rows.copy()
        if selected_district != "All districts":
            matching_rows = matching_rows.loc[matching_rows["district"].eq(selected_district)]
        if selected_indicator != "All facility types":
            matching_rows = matching_rows.loc[matching_rows["indicator"].eq(selected_indicator)]
        health_rows = matching_rows.copy()
        if selected_result == "Zero reported · review first":
            health_rows = health_rows.loc[health_rows["status"].eq("0 reported in this category")]
            health_rows = health_rows.sort_values(["district", "indicator"])
        elif selected_result == "Positive counts only":
            health_rows = health_rows.loc[health_rows["status"].eq("1+ reported in this category")]
            health_rows = health_rows.sort_values(["indicator", "reported_facilities", "district"])
        elif selected_result == "Not matched to source":
            health_rows = health_rows.loc[health_rows["status"].eq("Not matched to source")]
            health_rows = health_rows.sort_values(["indicator", "district"])
        else:
            health_rows = health_rows.sort_values(["indicator", "reported_facilities", "district"], na_position="last")
        health_metrics = st.columns(3)
        health_metrics[0].metric("District–facility rows for filters", f"{len(matching_rows):,}")
        health_metrics[1].metric("Categories with zero reported", f"{matching_rows['status'].eq('0 reported in this category').sum():,}")
        health_metrics[2].metric("Values not matched to source", f"{matching_rows['status'].eq('Not matched to source').sum():,}")
        health_view = pd.DataFrame({
            "District": health_rows["district"],
            "Medical facility type": health_rows["indicator"],
            "Facilities reported": health_rows["reported_facilities"].map(lambda value: f"{value:,.0f} reported" if pd.notna(value) else "Not matched to source"),
            "Source period": health_rows["period"],
        })
        st.dataframe(style_status_column(health_view, "Facilities reported"), hide_index=True, use_container_width=True, height=560)
        st.download_button(
            "Download medical facility comparison",
            health_view.to_csv(index=False).encode("utf-8-sig"),
            file_name="nirmanastra_medical_facility_counts.csv",
            mime="text/csv",
        )

    with roads_tab:
        st.subheader("Roads and wider infrastructure")
        st.warning("A complete, current district-by-district road dataset is not present in the collected project files. The dashboard cannot safely identify every district with the weakest road access yet.")
        partial_roads = tables["roads_partial"].rename(columns={
            "district": "District",
            "road_length_km_per_100_sq_km": "Road length per 100 km²",
            "report_summary_position": "Position in report summary",
        })[["District", "Position in report summary", "Road length per 100 km²"]]
        st.markdown("**Partial official reference · Gujarat District Good Governance Index, 2023**")
        st.write("The report summary names these three highest values for State Roads & Buildings Department road length per 100 km². It does not provide the full district value table in that summary, so other districts are not ranked or labeled as road-deficient here.")
        partial_roads["Road length per 100 km²"] = partial_roads["Road length per 100 km²"].map(lambda value: f"{value:.2f} km per 100 km²")
        st.dataframe(partial_roads, hide_index=True, use_container_width=True)
        st.download_button(
            "Download the partial road-density extract",
            tables["roads_partial"].to_csv(index=False).encode("utf-8-sig"),
            file_name="gujarat_dggi_road_density_2023_reported_top3.csv",
            mime="text/csv",
        )
        st.markdown("[Open the official DGGI Gujarat 2023 report](https://darpg.gov.in/sites/default/files/Gujarat_GGI.pdf)")
        st.caption("The report uses the 33-district geography before Vav-Tharad was created. It is context only, not a full current road-gap dataset.")


def render_district_profile(tables: dict[str, pd.DataFrame]) -> None:
    education = tables["education"]
    health = tables["health"]
    district_names = sorted(education["district_name_standardized"].dropna().unique())
    selected = st.selectbox("Choose a district", district_names, index=0, key="district_profile_select")
    edu_row = education.loc[education["district_name_standardized"].eq(selected)].iloc[0]
    health_row = health.loc[health["district_name_standardized"].eq(selected)].iloc[0]

    render_hero("District explorer", selected, "A source-aware profile across education, healthcare, and survey indicators.")
    top = st.columns(4)
    top[0].metric("Government schools", money_or_number(edu_row.get("total_government_schools")), help="Source period: 2021–22.")
    top[1].metric("Smart classroom coverage", money_or_number(100 * edu_row.get("schools_with_smart_classrooms", np.nan) / edu_row.get("total_government_schools", np.nan) if pd.notna(edu_row.get("total_government_schools")) and edu_row.get("total_government_schools") else np.nan, percent=True), help="Government-school source, 2021–22.")
    top[2].metric("RHS rural facility count", money_or_number(health_row.get("rhs_public_health_facilities_total")), help="Rural Health Statistics, 31 March 2020; not population-adjusted.")
    top[3].metric("Health Dynamics rural sub-centres", money_or_number(health_row.get("hdi_sc_rural_2024_25")), help="2024–25 draft; pre-split Banaskantha cannot be assigned to current districts.")

    if selected == "Banas Kantha" or selected == "Vav-Tharad":
        st.warning(
            "Many source rows use the Banaskantha geography before the 2025 split. Those values are left missing for both current districts; they are not zero and have not been apportioned."
        )

    tab_education, tab_health, tab_survey, tab_all = st.tabs(["School facilities", "Medical facilities", "Health survey", "All indicators"])
    with tab_education:
        st.subheader("School facilities reported for this district")
        st.caption("The counts without a facility and percentages use the denominator reported by the corresponding school dataset.")
        edu_rows = school_gap_rows(tables["features"])
        edu_rows = edu_rows.loc[edu_rows["district"].eq(selected)]
        edu_table = pd.DataFrame({
            "School facility / source period": [f"{label} · {period}" for label, period in zip(edu_rows["indicator"], edu_rows["period"])],
            "Coverage and Gujarat median": [
                f"{coverage:.1f}% · {abs(gap):.1f} points below median" if status == "Below Gujarat median" and pd.notna(coverage) and pd.notna(gap)
                else f"{coverage:.1f}% · at or above median" if status == "At or above Gujarat median" and pd.notna(coverage)
                else "Not matched"
                for coverage, gap, status in zip(edu_rows["coverage_pct"], edu_rows["gap_vs_median_pp"], edu_rows["status"])
            ],
            "Schools without facility / total": [
                f"{without:,.0f} / {total:,.0f}" if pd.notna(without) and pd.notna(total) else "Not matched"
                for without, total in zip(edu_rows["schools_without_facility"], edu_rows["school_total"])
            ],
        })
        st.dataframe(style_status_column(edu_table, "Coverage and Gujarat median"), hide_index=True, use_container_width=True, height=440)
        st.download_button(
            "Download this district's school facility profile",
            edu_table.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"nirmanastra_{normalize_name(selected)}_school_facilities.csv",
            mime="text/csv",
        )
    with tab_health:
        st.subheader("Medical facilities reported for this district")
        health_rows = health_facility_rows(health)
        health_rows = health_rows.loc[health_rows["district"].eq(selected)]
        health_rows = health_rows.sort_values(["reported_facilities", "indicator"], na_position="last")
        health_table = pd.DataFrame({
            "Medical facility type": health_rows["indicator"],
            "Facilities reported": health_rows["reported_facilities"].map(lambda value: f"{value:,.0f} reported" if pd.notna(value) else "Not matched to source"),
            "Source period": health_rows["period"],
        })
        st.dataframe(style_status_column(health_table, "Facilities reported"), hide_index=True, use_container_width=True, height=420)
        st.caption("Zero means none reported in that exact category. Health Dynamics is a 2024–25 draft; Ayushman Arogya Mandir counts are from August 2024. Counts are not population-adjusted or a live facility inventory.")
        st.download_button(
            "Download this district's medical facility profile",
            health_table.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"nirmanastra_{normalize_name(selected)}_medical_facilities.csv",
            mime="text/csv",
        )
    with tab_survey:
        st.subheader("Health services and child health indicators")
        survey_fields = HEALTH_SERVICE_INDICATORS + HEALTH_OUTCOME_INDICATORS
        survey_table = pd.DataFrame([
            {
                "Indicator": label,
                "Reported estimate (%)": (
                    f"{float(health_row[column]):.1f}%" if pd.notna(health_row.get(column)) else "Not matched"
                ),
                "Survey period": "NFHS-5 · 2019–21",
            }
            for label, column, _ in survey_fields
        ])
        st.dataframe(survey_table, hide_index=True, use_container_width=True, height=440)
        st.caption("NFHS-5 indicators are district survey estimates from 2019–21. They describe service coverage or health outcomes, not current facility capacity.")
    with tab_all:
        education_fields = [c for c in education.columns if c not in {"district_code", "district_name_standardized"} and not hidden_column(c)]
        health_fields = [c for c in health.columns if c not in {"district_code", "district_name_standardized"} and not hidden_column(c)]
        profile = pd.concat([
            pd.DataFrame({"Sector": "Education", "Indicator": [humanize(c) for c in education_fields], "Reported value": [edu_row.get(c, np.nan) for c in education_fields], "Source period": [period_for(c) for c in education_fields]}),
            pd.DataFrame({"Sector": "Healthcare", "Indicator": [humanize(c) for c in health_fields], "Reported value": [health_row.get(c, np.nan) for c in health_fields], "Source period": [period_for(c) for c in health_fields]}),
        ], ignore_index=True)
        profile["Reported value"] = profile["Reported value"].map(lambda value: "Not matched" if pd.isna(value) else f"{value:,.0f}" if isinstance(value, (int, float, np.number)) and float(value).is_integer() else f"{value:,.1f}" if isinstance(value, (int, float, np.number)) else str(value))
        st.dataframe(profile, hide_index=True, use_container_width=True, height=650)
        st.download_button(
            "Download the combined district profile",
            profile.to_csv(index=False).encode("utf-8-sig"),
            file_name=f"nirmanastra_{normalize_name(selected)}_profile.csv",
            mime="text/csv",
        )


def indicator_groups(features: pd.DataFrame, health: pd.DataFrame) -> dict[str, list[tuple[str, str, str]]]:
    groups = {
        "Education · school facility coverage": [item for item in EDUCATION_INDICATORS if item[1] in features.columns],
        "Healthcare · NFHS-5 service coverage": [item for item in HEALTH_SERVICE_INDICATORS if item[1] in health.columns],
        "Healthcare · NFHS-5 adverse outcomes": [item for item in HEALTH_OUTCOME_INDICATORS if item[1] in health.columns],
    }
    return groups


def render_gap_analysis(tables: dict[str, pd.DataFrame]) -> None:
    features = tables["features"]
    health = tables["health"]
    render_hero("Indicator comparison", "See how one district measure compares", "This page compares one percentage at a time with the median among districts that have valid data.")
    groups = indicator_groups(features, health)
    group_name = st.selectbox("Indicator family", list(groups), key="gap_family")
    choices = groups[group_name]
    labels = [entry[0] for entry in choices]
    label = st.selectbox("Indicator", labels, key="gap_indicator")
    indicator = next(item for item in choices if item[0] == label)
    _, column, direction = indicator
    source = features if column in features.columns else health
    data = source[["district_name_standardized", column]].copy()
    data[column] = pd.to_numeric(data[column], errors="coerce")
    data = data.dropna(subset=[column])
    valid_count = len(data)
    median = float(data[column].median())
    data["median_value"] = median
    if direction == "higher":
        data["relative_gap"] = median - data[column]
        direction_text = "Lower coverage is the review signal for this measure."
    else:
        data["relative_gap"] = data[column] - median
        direction_text = "Higher values are the review signal for this measure."
    data["relative_position"] = np.where(data["relative_gap"] > 0, "Review: farther from median", "At or beyond median in favorable direction")
    data = data.sort_values("relative_gap", ascending=False)

    cards = st.columns(3)
    cards[0].metric("Districts with valid values", f"{valid_count}/34")
    cards[1].metric("Gujarat median reference", f"{median:.1f}%")
    cards[2].metric("Favorable direction", "Higher" if direction == "higher" else "Lower")
    st.caption(f"{direction_text} The comparison gap is in percentage points. {period_for(column)}. The median is a descriptive reference, not a target.")

    chart_col, map_col = st.columns([1.05, 0.95], gap="large")
    with chart_col:
        chart_data = data.sort_values(column, ascending=(direction == "higher"))
        chart_data["District"] = chart_data["district_name_standardized"]
        chart_data["Status"] = chart_data["relative_position"]
        fig = px.bar(
            chart_data,
            x=column,
            y="District",
            orientation="h",
            color="Status",
            color_discrete_map={"Review: farther from median": PALETTE["gold"], "At or beyond median in favorable direction": PALETTE["teal"]},
            hover_data={"relative_gap": ":.1f", "median_value": ":.1f", "Status": True, column: ":.1f"},
            labels={column: "Reported value (%)", "District": "", "Status": "Comparison"},
        )
        fig.add_vline(x=median, line_dash="dash", line_color=PALETTE["navy"], annotation_text=f"Gujarat median {median:.1f}%")
        fig.update_layout(margin={"l": 0, "r": 10, "t": 15, "b": 15}, legend={"orientation": "h", "y": 1.02, "x": 0})
        st.plotly_chart(style_figure(fig, height=610), use_container_width=True, config={"displayModeBar": False})
    with map_col:
        map_fig = render_map(
            source.set_index("district_name_standardized")[column],
            title=f"{label} · available district values",
            color_title="Percent",
            colorscale=LOWER_IS_BETTER_SCALE if direction == "lower" else HIGHER_IS_BETTER_SCALE,
        )
        if map_fig is None:
            st.warning("No matching current-district map values are available for this indicator.")
        else:
            st.plotly_chart(style_figure(map_fig), use_container_width=True, config={"displayModeBar": False})
        st.caption("For this measure, teal marks the favorable direction and red marks the review direction. Gray = historical Banaskantha boundary, unassigned; Vav-Tharad has no separate polygon in the boundary source.")

    view = data.rename(columns={column: "Reported value (%)", "district_name_standardized": "District", "median_value": "Gujarat median (%)", "relative_gap": "Difference in review direction (percentage points)", "relative_position": "Comparison"})
    view["Source period"] = period_for(column)
    st.subheader("District comparison · largest review signals first")
    st.caption("A positive difference marks a value farther from the median in the review direction; it does not establish an unmet standard.")
    st.dataframe(style_status_column(view), hide_index=True, use_container_width=True, height=480)
    st.download_button("Download this indicator comparison", view.to_csv(index=False).encode("utf-8-sig"), file_name=f"nirmanastra_gap_{normalize_name(label)}.csv", mime="text/csv")


def pca_results(features: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame, np.ndarray]:
    matrix = features[["district_name_standardized", *EDUCATION_PCA_COLUMNS]].dropna().copy()
    values = matrix[EDUCATION_PCA_COLUMNS].astype(float)
    std = values.std(axis=0, ddof=0).replace(0, 1)
    z = (values - values.mean(axis=0)) / std
    covariance = z.to_numpy().T @ z.to_numpy() / len(z)
    eigenvalues, eigenvectors = np.linalg.eigh(covariance)
    order = np.argsort(eigenvalues)[::-1]
    eigenvalues = eigenvalues[order]
    eigenvectors = eigenvectors[:, order]
    if eigenvectors[:, 0].mean() < 0:
        eigenvectors[:, 0] *= -1
    explained = eigenvalues / eigenvalues.sum()
    scores = z.to_numpy() @ eigenvectors
    score_frame = pd.DataFrame({
        "District": matrix["district_name_standardized"].to_numpy(),
        "PC1": scores[:, 0],
        "PC2": scores[:, 1],
    })
    loadings = pd.DataFrame({
        "Indicator": [humanize(column) for column in EDUCATION_PCA_COLUMNS],
        "PC1 loading": eigenvectors[:, 0],
        "PC2 loading": eigenvectors[:, 1],
    }).sort_values("PC1 loading", ascending=False)
    return score_frame, loadings, explained


def render_patterns(tables: dict[str, pd.DataFrame]) -> None:
    render_hero("Infrastructure profile + patterns", "A score only helps when it means something", "PCA is used to inspect shared patterns in comparable school-facility coverage, not to force a statewide rank.")
    scores, loadings, explained = pca_results(tables["features"])
    pc1_share = float(explained[0])
    pc12_share = float(explained[:2].sum())
    columns = st.columns(3)
    columns[0].metric("Matched districts", f"{len(scores)}/34")
    columns[1].metric("PC1 variance explained", f"{pc1_share:.1%}")
    columns[2].metric("PC1 + PC2 variance", f"{pc12_share:.1%}")

    st.warning(
        "A single education infrastructure index is not published: PC1 captures only about 31% of the variation and its loadings do not move together. "
        "The PCA plot below is an exploratory profile, not an adequacy score or district ranking."
    )
    left, right = st.columns([1.1, 0.9], gap="large")
    with left:
        fig = px.scatter(
            scores,
            x="PC1",
            y="PC2",
            hover_name="District",
            text="District",
            color="PC1",
            color_continuous_scale=["#d7efed", "#1b8a83", "#142943"],
            labels={"PC1": f"PC1 ({explained[0]:.1%})", "PC2": f"PC2 ({explained[1]:.1%})"},
        )
        fig.update_traces(textposition="top center", marker={"size": 9, "line": {"width": 1, "color": "white"}})
        fig.update_layout(height=500, margin={"l": 10, "r": 10, "t": 20, "b": 10})
        st.plotly_chart(style_figure(fig), use_container_width=True, config={"displayModeBar": False})
    with right:
        scree = pd.DataFrame({"Component": [f"PC{i+1}" for i in range(len(explained))], "Variance explained": explained})
        fig = px.bar(scree, x="Component", y="Variance explained", color_discrete_sequence=[PALETTE["teal"]])
        fig.update_yaxes(tickformat=".0%")
        fig.update_layout(height=300, margin={"l": 5, "r": 5, "t": 25, "b": 5}, title={"text": "Variance by component", "font": {"color": PALETTE["navy"]}})
        st.plotly_chart(style_figure(fig), use_container_width=True, config={"displayModeBar": False})
        st.markdown("**Indicator loadings**")
        st.dataframe(loadings, hide_index=True, use_container_width=True)

    st.caption("PCA inputs: seven 2019–20 UDISE+ school-facility coverage percentages. The 32 matched districts are standardized per indicator before PCA. Smart-classroom coverage is a separate 2021–22 measure and is not mixed into this analysis.")
    st.subheader("Pattern methods")
    st.write("Clustering is not forced on 32 matched districts and seven related measures: a cluster count would be unstable and easy to over-interpret. For practical exploration, use the indicator-level median gaps and district profiles. Source IQR flags are shown in Data quality as review prompts, not as confirmed anomalies.")

    outliers = tables["outliers"].copy()
    if not outliers.empty:
        mask = ~outliers["dataset"].astype(str).str.contains("pgi_d", case=False, na=False)
        mask &= ~outliers["column"].astype(str).map(hidden_column)
        outliers = outliers.loc[mask]
    st.metric("Included-source IQR review flags", f"{len(outliers):,}")
    if not outliers.empty:
        st.dataframe(friendly_table(outliers.sort_values(["dataset", "column", "value"])), hide_index=True, use_container_width=True, height=340)


def load_source_table(row: pd.Series) -> tuple[pd.DataFrame, str]:
    file_name = str(row["file_name"]).replace("\\", "/")
    raw_path = ROOT / file_name
    stem = Path(file_name).stem
    processed_path = PROCESSED / f"{stem}_cleaned.csv"
    path = processed_path if processed_path.exists() else raw_path
    return pd.read_csv(path, low_memory=False), str(path.relative_to(ROOT))


def render_data_quality(tables: dict[str, pd.DataFrame]) -> None:
    render_hero("Data quality + source register", "Every indicator has a trail", "Inspect coverage, missingness, validation flags, source periods, and the files used by the dashboard.")
    quality = tables["quality"].copy()
    missing_total = int(pd.to_numeric(quality["missing_cells"], errors="coerce").fillna(0).sum())
    outlier_total = len(tables["outliers"])
    invalid_total = len(tables["invalid"])
    cards = st.columns(3)
    cards[0].metric("Missing source cells", f"{missing_total:,}", help="Missing values are not imputed; see source and district coverage.")
    cards[1].metric("Invalid-value flags", f"{invalid_total:,}", help="Flags are retained for review; raw source files are unchanged.")
    cards[2].metric("IQR review flags", f"{outlier_total:,}", help="Unusual values are not automatically errors and are not removed.")

    with st.expander("Validation summary", expanded=True):
        visible_quality = quality.copy()
        visible_quality["dashboard_scope"] = np.where(
            visible_quality["dataset"].astype(str).str.contains("pgi_d", case=False),
            "Source retained; excluded from dashboard analysis",
            "Included or retained for source audit",
        )
        st.dataframe(friendly_table(visible_quality), hide_index=True, use_container_width=True, height=390)
    st.subheader("Known data gaps")
    st.dataframe(friendly_table(tables["gaps"]), hide_index=True, use_container_width=True)

    inventory = tables["inventory"].copy()
    inventory["dashboard_use"] = np.where(
        inventory["dataset_name"].astype(str).str.contains("pgi_d", case=False),
        "Excluded from dashboard analysis (digital-learning domain)",
        np.where(
            inventory["file_format"].astype(str).str.upper().eq("GEOJSON"),
            "Map only; historical boundary caveat",
            np.where(
                inventory["dataset_name"].astype(str).str.contains("dggi_road_density", case=False),
                "Partial top-three road context; not a full district ranking",
                "Available in source browser / profile",
            ),
        ),
    )
    st.subheader("Source inventory")
    st.dataframe(friendly_table(inventory), hide_index=True, use_container_width=True, height=340)

    st.subheader("Browse collected source tables")
    csv_inventory = inventory.loc[
        inventory["file_format"].astype(str).str.upper().eq("CSV")
        & ~inventory["file_name"].astype(str).str.contains("education_pgi_d", case=False)
    ].reset_index(drop=True)
    labels = csv_inventory["dataset_name"].tolist()
    source_label = st.selectbox("Source dataset", labels, format_func=humanize, key="source_browser_select")
    selected_row = csv_inventory.loc[csv_inventory["dataset_name"].eq(source_label)].iloc[0]
    frame, file_used = load_source_table(selected_row)
    frame = frame.drop(columns=[column for column in frame.columns if hidden_column(column)], errors="ignore")
    st.markdown(f"**Source:** [{selected_row['source_organization']}]({selected_row['source_url']})")
    st.caption(f"Period: {selected_row['reference_year_or_period']} · Coverage: {selected_row['geographic_coverage']} · Limitations: {selected_row['known_limitations']}")
    st.caption(f"Viewing `{file_used}` · {len(frame):,} rows × {len(frame.columns)} columns. Connectivity columns and PGI-D are omitted from this dashboard browser.")
    candidates = list(frame.columns)
    default_columns = candidates[: min(12, len(candidates))]
    selected_columns = st.multiselect("Visible columns", candidates, format_func=humanize, default=default_columns, key=f"cols_{normalize_name(source_label)}")
    search = st.text_input("Filter displayed rows by text", key=f"search_{normalize_name(source_label)}")
    view = frame[selected_columns].copy() if selected_columns else frame.iloc[:, :0].copy()
    if search.strip() and not view.empty:
        text_cols = list(view.select_dtypes(include="object").columns)
        if text_cols:
            match = view[text_cols].fillna("").astype(str).apply(
                lambda column: column.str.contains(re.escape(search.strip()), case=False, na=False)
            ).any(axis=1)
            view = view.loc[match]
    view = friendly_table(view)
    st.dataframe(view, hide_index=True, use_container_width=True, height=450)
    st.download_button(
        "Download displayed source rows",
        view.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"nirmanastra_source_{normalize_name(source_label)}.csv",
        mime="text/csv",
    )

    st.subheader("Dashboard-ready district tables")
    export_cols = st.columns(3)
    for container, title, key, filename in [
        (export_cols[0], "Education profile", "education", "education_profile.csv"),
        (export_cols[1], "Healthcare profile", "health", "healthcare_profile.csv"),
        (export_cols[2], "Feature table", "features", "district_features.csv"),
    ]:
        visible = friendly_table(tables[key].drop(columns=[c for c in tables[key].columns if hidden_column(c)], errors="ignore"))
        with container:
            st.download_button(title, visible.to_csv(index=False).encode("utf-8-sig"), file_name=filename, mime="text/csv", use_container_width=True)


@st.cache_data(show_spinner=False)
def fitted_alert_results(category: str, contamination: float) -> tuple[pd.DataFrame, dict]:
    """Fit one cached period-specific model using the dashboard's cleaned profile."""
    if category == "Education":
        model_input, _ = education_input(tables["education"])
        period = "UDISE+ 2019–20"
    else:
        model_input, _ = healthcare_input(tables["health"])
        period = "Health Dynamics 2024–25 draft"
    return run_alert_model(model_input, category=category, period=period, contamination=contamination)


def render_ml_alerts() -> None:
    render_hero(
        "Exploratory machine learning",
        "District Infrastructure Alert Detection",
        "Separate education and healthcare Isolation Forest models surface unusual patterns within each source period.",
    )
    st.warning("Alert / No Alert describes statistical unusualness relative to this district sample. It does not establish infrastructure deficiency, service quality, or development status.")
    category = st.radio("Analysis", ["Education", "Healthcare"], horizontal=True, key="ml_alert_category")
    contamination = st.number_input(
        "Expected anomaly fraction (contamination)", min_value=0.01, max_value=0.49,
        value=0.10, step=0.01, key="ml_alert_contamination",
        help="This sets the Isolation Forest outlier threshold. It is not a measured error rate.",
    )
    try:
        results, summary = fitted_alert_results(category, float(contamination))
    except AlertModelError as exc:
        st.error(str(exc))
        return

    cards = st.columns(4)
    cards[0].metric("Districts analysed", str(summary["districts_analysed"]), help=summary["reference_period"])
    cards[1].metric("Alerts", str(summary["alerts"]))
    cards[2].metric("No Alert", str(summary["no_alert"]))
    cards[3].metric("Indicators used", str(len(summary["features_used"])))
    st.caption(f"Isolation Forest · 300 trees · random_state=42 · contamination={summary['contamination']} · larger score = more unusual.")

    st.subheader("District anomaly scores")
    score_fig = px.bar(
        results.sort_values("anomaly_score"), x="anomaly_score", y="district_name_standardized",
        color="alert", orientation="h", color_discrete_map={"Alert": PALETTE["red"], "No Alert": PALETTE["blue"]},
        labels={"anomaly_score": "Anomaly score (higher = more unusual)", "district_name_standardized": "District", "alert": "Detection"},
    )
    score_fig.update_layout(height=max(480, len(results) * 20), showlegend=True)
    st.plotly_chart(style_figure(score_fig), use_container_width=True, config={"displayModeBar": False})

    st.subheader("District-wise results")
    display_columns = ["district_name_standardized", "category", "reference_period", "alert", "anomaly_score", "unusual_indicators", "explanation"]
    display = results[display_columns].rename(columns={
        "district_name_standardized": "District", "category": "Category", "reference_period": "Reference period",
        "alert": "Detection", "anomaly_score": "Anomaly score", "unusual_indicators": "Unusual indicators", "explanation": "Explanation",
    })
    st.dataframe(display, hide_index=True, use_container_width=True, height=460)
    st.download_button(
        "Download alert results CSV", results.to_csv(index=False).encode("utf-8-sig"),
        file_name=f"{category.casefold()}_district_alerts.csv", mime="text/csv",
    )

    alerts = results.loc[results["alert"].eq("Alert")]
    if not alerts.empty:
        st.subheader("Explore an alert")
        selected = st.selectbox("District", alerts["district_name_standardized"].tolist(), key="ml_alert_district")
        row = alerts.loc[alerts["district_name_standardized"].eq(selected)].iloc[0]
        st.info(row["explanation"])
        st.caption("Indicator deviations are peer comparisons, not Isolation Forest feature-importance scores.")
        feature = st.selectbox("Compare an indicator across districts", summary["features_used"], key="ml_alert_feature")
        compare = results[["district_name_standardized", feature, "alert"]].sort_values(feature)
        feature_fig = px.bar(
            compare, x=feature, y="district_name_standardized", color="alert", orientation="h",
            color_discrete_map={"Alert": PALETTE["red"], "No Alert": PALETTE["blue"]},
            labels={feature: feature, "district_name_standardized": "District", "alert": "Detection"},
        )
        feature_fig.update_layout(height=max(480, len(compare) * 20), showlegend=True)
        st.plotly_chart(style_figure(feature_fig), use_container_width=True, config={"displayModeBar": False})
    else:
        st.info("No districts were flagged at this contamination setting.")

    with st.expander("Model method and limitations"):
        st.markdown("""
**Separate models and reporting periods**

- Education uses seven UDISE+ facility coverage percentages for 2019–20.
- Healthcare uses five facility-type counts from the 2024–25 Health Dynamics draft.
- District IDs/names and indicators from other reporting periods are not model features. The existing standardized district names are preserved for output.
- Invalid/infinite values are handled as missing, unusable or constant features are removed, remaining gaps use median imputation, and StandardScaler scales numeric features.
- Alert explanations show the largest feature deviations from peer medians. Isolation Forest does not expose native feature importance.

There are no verified alert labels, so accuracy, precision, recall, and F1 are not reported. Only 32 matched districts are available; the small cross-sectional sample and chosen contamination/feature set affect results. These alerts indicate unusual values, not actual infrastructure need, adequacy, service quality, or causation. Healthcare observations use a draft source and old district boundaries; the historical Banaskantha record is not assigned to either successor district.
""")


tables = get_tables()

with st.sidebar:
    st.markdown("## 🧭 Nirmanastra")
    st.caption("Gujarat · district facility review")
    page = st.radio(
        "Navigate",
        ["District needs", "Overview", "District profile", "Indicator comparison", "Index & patterns", "ML Alert Detection", "Data quality & sources"],
        label_visibility="collapsed",
    )
    st.divider()
    st.markdown("**Geography**")
    st.caption("34 current districts · legacy data mostly matches 32")
    st.markdown("**Road data**")
    st.caption("Only partial 2023 reference; no complete district road table")
    st.markdown("**Digital connectivity**")
    st.caption("Excluded from dashboard analysis")
    st.markdown("**Interpretation**")
    st.caption("Comparisons are review signals, not service targets.")

if page == "District needs":
    render_gap_finder(tables)
elif page == "Overview":
    render_home(tables)
elif page == "District profile":
    render_district_profile(tables)
elif page == "Indicator comparison":
    render_gap_analysis(tables)
elif page == "Index & patterns":
    render_patterns(tables)
elif page == "ML Alert Detection":
    render_ml_alerts()
else:
    render_data_quality(tables)

st.markdown(
    "<div class='small-note' style='text-align:center;padding:1.4rem 0 0.5rem'>"
    "Nirmanastra · Digital connectivity omitted · Road comparison is partial · Read each indicator's source period"
    "</div>",
    unsafe_allow_html=True,
)
