"""Generate complete English and Hinglish project guides for Nirmanastra."""

from __future__ import annotations

from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import (
    BaseDocTemplate,
    Frame,
    PageBreak,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)


ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "output" / "pdf"
OUTPUT.mkdir(parents=True, exist_ok=True)

NAVY = colors.HexColor("#172B43")
TEAL = colors.HexColor("#17766F")
BLUE = colors.HexColor("#285F9E")
GOLD = colors.HexColor("#B97822")
LIGHT = colors.HexColor("#F3F6FA")
LINE = colors.HexColor("#D3DCE8")
MUTED = colors.HexColor("#52657A")
WHITE = colors.white


class GuideDocTemplate(BaseDocTemplate):
    def __init__(self, filename: str, title: str):
        super().__init__(
            filename,
            pagesize=A4,
            rightMargin=18 * mm,
            leftMargin=18 * mm,
            topMargin=20 * mm,
            bottomMargin=18 * mm,
            title=title,
            author="Nirmanastra Project",
            subject="Project architecture, data pipeline, dashboard, and operating guide",
        )
        frame = Frame(self.leftMargin, self.bottomMargin, self.width, self.height, id="body")
        self.addPageTemplates(PageTemplate(id="guide", frames=[frame], onPage=self._decorate))

    def _decorate(self, canvas, doc):
        canvas.saveState()
        if doc.page > 1:
            canvas.setStrokeColor(LINE)
            canvas.setLineWidth(0.6)
            canvas.line(18 * mm, A4[1] - 13 * mm, A4[0] - 18 * mm, A4[1] - 13 * mm)
            canvas.setFont("Helvetica-Bold", 8)
            canvas.setFillColor(NAVY)
            canvas.drawString(18 * mm, A4[1] - 10 * mm, "NIRMANASTRA")
            canvas.setFont("Helvetica", 8)
            canvas.setFillColor(MUTED)
            canvas.drawRightString(A4[0] - 18 * mm, A4[1] - 10 * mm, "Gujarat district intelligence")
        canvas.setStrokeColor(LINE)
        canvas.line(18 * mm, 12 * mm, A4[0] - 18 * mm, 12 * mm)
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(MUTED)
        canvas.drawString(18 * mm, 8 * mm, "Source-aware descriptive decision support - not an adequacy certificate")
        canvas.drawRightString(A4[0] - 18 * mm, 8 * mm, f"Page {doc.page}")
        canvas.restoreState()


def styles():
    base = getSampleStyleSheet()
    return {
        "title": ParagraphStyle(
            "Title", parent=base["Title"], fontName="Helvetica-Bold", fontSize=26,
            leading=31, textColor=WHITE, alignment=TA_LEFT, spaceAfter=8,
        ),
        "subtitle": ParagraphStyle(
            "Subtitle", parent=base["Normal"], fontName="Helvetica", fontSize=12,
            leading=18, textColor=colors.HexColor("#E8F0F7"), spaceAfter=8,
        ),
        "h1": ParagraphStyle(
            "H1", parent=base["Heading1"], fontName="Helvetica-Bold", fontSize=18,
            leading=22, textColor=NAVY, spaceBefore=6, spaceAfter=10,
        ),
        "h2": ParagraphStyle(
            "H2", parent=base["Heading2"], fontName="Helvetica-Bold", fontSize=13,
            leading=17, textColor=BLUE, spaceBefore=9, spaceAfter=6,
        ),
        "body": ParagraphStyle(
            "Body", parent=base["BodyText"], fontName="Helvetica", fontSize=9.4,
            leading=14, textColor=NAVY, spaceAfter=6,
        ),
        "small": ParagraphStyle(
            "Small", parent=base["BodyText"], fontName="Helvetica", fontSize=8,
            leading=11, textColor=MUTED, spaceAfter=4,
        ),
        "bullet": ParagraphStyle(
            "Bullet", parent=base["BodyText"], fontName="Helvetica", fontSize=9.2,
            leading=13.5, textColor=NAVY, leftIndent=12, firstLineIndent=-7, spaceAfter=4,
        ),
        "code": ParagraphStyle(
            "Code", parent=base["Code"], fontName="Courier", fontSize=7.6,
            leading=10.5, textColor=colors.HexColor("#1E293B"), backColor=colors.HexColor("#EEF2F7"),
            borderColor=LINE, borderWidth=0.5, borderPadding=7, spaceBefore=4, spaceAfter=8,
        ),
        "callout": ParagraphStyle(
            "Callout", parent=base["BodyText"], fontName="Helvetica-Bold", fontSize=9.2,
            leading=14, textColor=TEAL, backColor=colors.HexColor("#EAF5F3"),
            borderColor=colors.HexColor("#A9D5CF"), borderWidth=0.7, borderPadding=8,
            spaceBefore=5, spaceAfter=9,
        ),
        "table": ParagraphStyle(
            "Table", parent=base["BodyText"], fontName="Helvetica", fontSize=7.5,
            leading=10, textColor=NAVY,
        ),
        "table_head": ParagraphStyle(
            "TableHead", parent=base["BodyText"], fontName="Helvetica-Bold", fontSize=7.5,
            leading=10, textColor=WHITE, alignment=TA_CENTER,
        ),
    }


def P(text: str, style: ParagraphStyle) -> Paragraph:
    safe_text = str(text).translate(str.maketrans({
        "‐": "-", "‑": "-", "‒": "-", "–": "-", "—": "-", "−": "-",
        "‘": "'", "’": "'", "“": '"', "”": '"', "…": "...",
    }))
    return Paragraph(safe_text, style)


def bullet(text: str, s) -> Paragraph:
    return P(f"- {text}", s["bullet"])


def heading(text: str, s, level: int = 1) -> Paragraph:
    return P(text, s["h1"] if level == 1 else s["h2"])


def table(rows, widths, s, header=True):
    converted = []
    for row_index, row in enumerate(rows):
        style = s["table_head"] if header and row_index == 0 else s["table"]
        converted.append([P(str(cell), style) for cell in row])
    result = Table(converted, colWidths=widths, repeatRows=1 if header else 0, hAlign="LEFT")
    result.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY if header else LIGHT),
        ("TEXTCOLOR", (0, 0), (-1, 0), WHITE if header else NAVY),
        ("GRID", (0, 0), (-1, -1), 0.4, LINE),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [WHITE, LIGHT]),
    ]))
    return result


def title_page(story, s, title, language, summary):
    cover = Table(
        [[P("NIRMANASTRA", s["title"]), P(language, s["subtitle"])],
         [P(title, s["subtitle"]), ""]],
        colWidths=[125 * mm, 34 * mm], rowHeights=[38 * mm, 23 * mm],
    )
    cover.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), NAVY),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 14),
        ("RIGHTPADDING", (0, 0), (-1, -1), 14),
        ("TOPPADDING", (0, 0), (-1, -1), 12),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ("LINEBELOW", (0, 0), (-1, 0), 1, colors.HexColor("#4D718E")),
    ]))
    story.extend([
        Spacer(1, 24 * mm), cover, Spacer(1, 13 * mm),
        P(summary, ParagraphStyle("CoverSummary", parent=s["body"], fontSize=12, leading=19, textColor=NAVY)),
        Spacer(1, 12 * mm),
        table([
            ["Document scope", "Included"],
            ["Project purpose and users", "Yes"],
            ["Datasets, periods, and limitations", "Yes"],
            ["Data pipeline and folder structure", "Yes"],
            ["Dashboard and code explanation", "Yes"],
            ["Setup, testing, and operations", "Yes"],
            ["Recent stability improvements", "Yes"],
            ["Future roadmap", "Yes"],
        ], [88 * mm, 70 * mm], s),
        Spacer(1, 12 * mm),
        P("Prepared 16 November 2026", s["small"]),
        PageBreak(),
    ])


DATA_ROWS_EN = [
    ["Dataset", "Reference period", "Role in project"],
    ["LGD district master + Vav-Tharad record", "2026 snapshot / 2 Oct 2025 formation", "Defines the 34 current districts and preserves lineage."],
    ["Government schools", "2021-22", "School counts and smart-classroom coverage."],
    ["UDISE+ enrolment", "Primarily 2019-20", "District enrolment totals; earlier years have incomplete coverage."],
    ["UDISE+ infrastructure", "2015-16, 2018-19, 2019-20", "Comparable school-facility coverage measures."],
    ["Rural Health Statistics", "31 Mar 2020", "Public rural facility counts by type."],
    ["Ayushman Arogya Mandir", "12 Aug 2024", "Operational AAM facility counts."],
    ["NFHS-5 district factsheet", "2019-21", "Survey-based service coverage and health outcomes."],
    ["Health Dynamics draft", "As of 31 Mar 2025", "Recent district facility counts; explicitly provisional."],
    ["District boundary GeoJSON", "Layer edited 10 Dec 2025", "Map geometry with 33 pre-split polygons."],
    ["Gujarat DGGI road extract", "2023", "Partial top-three road-density context only."],
]


DATA_ROWS_HI = [
    ["Dataset", "Reference period", "Project mein role"],
    ["LGD district master + Vav-Tharad record", "2026 snapshot / formation 2 Oct 2025", "34 current districts define karta hai aur lineage preserve karta hai."],
    ["Government schools", "2021-22", "School counts aur smart-classroom coverage."],
    ["UDISE+ enrolment", "Mainly 2019-20", "District enrolment totals; older years incomplete hain."],
    ["UDISE+ infrastructure", "2015-16, 2018-19, 2019-20", "School facility coverage indicators."],
    ["Rural Health Statistics", "31 Mar 2020", "Public rural health facilities ke type-wise counts."],
    ["Ayushman Arogya Mandir", "12 Aug 2024", "Operational AAM facilities ke counts."],
    ["NFHS-5 district factsheet", "2019-21", "Survey-based services aur health outcomes."],
    ["Health Dynamics draft", "As of 31 Mar 2025", "Recent district facility counts; provisional source."],
    ["District boundary GeoJSON", "Layer edited 10 Dec 2025", "33 pre-split polygons wala local map layer."],
    ["Gujarat DGGI road extract", "2023", "Sirf top-three road-density context, complete ranking nahi."],
]


def add_contents(story, s, language):
    heading_text = "Contents and reading path" if language == "English" else "Contents aur reading path"
    story.append(heading(heading_text, s))
    sections = [
        "1. Project purpose and scope",
        "2. Data sources and geography",
        "3. End-to-end data pipeline",
        "4. Folder and file architecture",
        "5. Dashboard pages and user workflow",
        "6. Code explanation",
        "7. Data-quality safeguards",
        "8. Setup, launch, and testing",
        "9. Changes completed in November 2026",
        "10. Limitations and responsible interpretation",
        "11. Recommended roadmap",
        "12. Glossary and command reference",
    ]
    for item in sections:
        story.append(bullet(item, s))
    story.append(P(
        "The guide starts with the problem, then explains where the data comes from, how code transforms it, and how the dashboard presents it. The final sections describe operations, changes, limitations, and next steps."
        if language == "English" else
        "Guide pehle problem explain karti hai, phir data sources, processing code, dashboard workflow aur operations batati hai. Last sections mein recent changes, limitations aur next steps hain.",
        s["callout"],
    ))
    story.append(PageBreak())


def english_story():
    s = styles(); story = []
    title_page(story, s, "Complete project and code explanation", "ENGLISH EDITION",
               "A practical, source-aware guide to the Gujarat education and healthcare district dashboard, its data, its code, its limitations, and its operating model.")
    add_contents(story, s, "English")

    story += [heading("1. Project purpose and scope", s),
              P("Nirmanastra is a local Streamlit dashboard and reproducible data project for reviewing district-level education and healthcare conditions in Gujarat. It brings together official public sources that use different periods, definitions, and district boundaries. Its primary job is to make those sources explorable without hiding their limitations.", s["body"]),
              heading("What problem does it solve?", s, 2)]
    for text in [
        "Official district data is distributed across catalogues, reports, workbooks, and APIs.",
        "The same district may have spelling differences or may belong to a historical boundary.",
        "A blank value, a reported zero, and an unmatched historical district have different meanings.",
        "Education and health indicators come from different years and must not be merged into a false single truth.",
        "A decision maker needs a readable district profile, comparison view, map, and source trail.",
    ]: story.append(bullet(text, s))
    story += [heading("Intended users", s, 2),
              P("The dashboard is useful for students, researchers, planners, public-policy teams, and reviewers who need a defensible descriptive overview. It is not a hospital-capacity certification system, a causal model, or an automated funding authority.", s["body"]),
              heading("Current boundaries of scope", s, 2)]
    for text in [
        "Geography: 34 current Gujarat districts, with explicit handling of legacy boundaries.",
        "Sectors: education facilities, enrolment, public health facilities, selected service-coverage measures, and selected health outcomes.",
        "Digital connectivity is intentionally excluded.",
        "Road information is partial context only and is never presented as a complete ranking.",
        "The project is descriptive. It does not claim that correlation proves causation.",
    ]: story.append(bullet(text, s))

    story += [PageBreak(), heading("2. Data sources and geography", s),
              P("Every source keeps its own period and meaning. The data inventory records URLs, units, geography, reference dates, and known limitations. Raw source files are retained for audit, while processed copies are used by the dashboard.", s["body"]),
              table(DATA_ROWS_EN, [48*mm, 35*mm, 76*mm], s),
              heading("Why district lineage matters", s, 2),
              P("Vav-Tharad was formed from Banaskantha in 2025. Older records describe the pre-split Banaskantha geography. Nirmanastra does not guess how to divide those historical values between current Banaskantha and Vav-Tharad. Those fields remain missing or explicitly boundary-ambiguous.", s["body"]),
              P("The map has 33 pre-split polygons. It marks the old Banas Kantha area as historical/unassigned instead of inventing a Vav-Tharad polygon. Consequently, exact current-district map comparisons cover 32 districts.", s["callout"]),
              heading("Missing versus zero", s, 2),
              P("A zero means the source explicitly reported zero. Missing means the source did not provide a usable value, the district could not be matched, or a value was invalidated. Treating missing as zero would create false deprivation signals, so the code keeps them separate.", s["body"])]

    story += [PageBreak(), heading("3. End-to-end data pipeline", s)]
    pipeline = [
        ["Stage", "Main code", "Output and responsibility"],
        ["1. Collection", "scripts/collect_datasets.py", "Downloads or copies official sources, extracts Gujarat records, and writes data_inventory.csv."],
        ["2. Validation", "scripts/validate_datasets.py", "Normalizes safe formatting, checks missing values, duplicates, invalid ranges, outliers, district matches, and source years."],
        ["3. Analytical tables", "scripts/build_analytical_datasets.py", "Builds district education and healthcare profiles while preserving periods and boundary warnings."],
        ["4. EDA", "scripts/run_eda.py", "Produces descriptive summaries, relationships, missingness charts, and distribution figures."],
        ["5. Features", "scripts/build_features.py", "Builds documented coverage percentages, log transforms, and standardized descriptive columns."],
        ["6. Presentation", "app.py", "Loads processed tables and renders the interactive dashboard."],
    ]
    story += [table(pipeline, [29*mm, 48*mm, 82*mm], s),
              heading("Reproducibility principle", s, 2),
              P("Raw CSVs remain unchanged. Validation creates processed copies and reports. No missing values are imputed, no outliers are silently removed, and invalid NFHS percentage values remain visible in the audit trail even when excluded from analytical calculations.", s["body"]),
              P("Canonical data flow: official source -> data/raw -> validation reports + data/processed -> EDA/features -> Streamlit dashboard.", s["code"])]

    story += [PageBreak(), heading("4. Folder and file architecture", s)]
    folders = [
        ["Path", "Purpose"],
        ["data/raw/", "Canonical source CSV and GeoJSON files. These are the audit inputs."],
        ["data/source_files/", "Supporting original workbooks where available."],
        ["data/processed/", "Cleaned copies, analytical district tables, feature table, and dictionary."],
        ["reports/", "Quality summaries, coverage reports, gaps, statistics, figures, and server logs."],
        ["notebooks/", "Four documented stages: collection, validation, EDA, and feature engineering."],
        ["scripts/", "Executable pipeline code plus PDF-guide generator."],
        ["tests/", "Standard-library integrity tests for required outputs, district count, and compatibility copies."],
        ["app.py", "Main Streamlit presentation layer."],
        ["launcher.pyw", "Windows GUI that starts, opens, and stops a local dashboard process."],
        ["Start_Nirmanastra.bat", "Double-click launcher entry point with stale-environment detection."],
        ["Run_Nirmanastra_Server.cmd", "Headless background-style server command with log redirection."],
    ]
    story += [table(folders, [55*mm, 104*mm], s),
              P("A small set of identical CSV files remains in the project root for backward compatibility. data/raw is the canonical location, and an automated test detects divergence.", s["callout"])]

    story += [PageBreak(), heading("5. Dashboard pages and user workflow", s)]
    pages = [
        ["Page", "What the user can do"],
        ["District needs", "Review school facility gaps and medical facility records, with zero-first and missing-aware logic."],
        ["Overview", "See statewide coverage, headline metrics, contextual charts, and map summaries."],
        ["District profile", "Select one district and inspect education, facilities, outcomes, periods, and warnings."],
        ["Indicator comparison", "Compare one measure across districts against the valid-district median."],
        ["Index & patterns", "Explore PCA for selected school-facility coverage variables without labeling it an adequacy index."],
        ["Data quality & sources", "Inspect inventory entries, reports, source rows, search, and downloadable dashboard tables."],
    ]
    story += [table(pages, [43*mm, 116*mm], s),
              heading("Typical workflow", s, 2)]
    for text in [
        "Start with District needs to identify review candidates.",
        "Open District profile to understand the district across sources.",
        "Use Indicator comparison for a single, clearly defined measure.",
        "Read the source period and missing-data warning before interpreting a value.",
        "Use Data quality & sources to trace the result back to its origin.",
    ]: story.append(bullet(text, s))

    story += [PageBreak(), heading("6. Code explanation", s),
              heading("6.1 app.py - configuration and data loading", s, 2),
              P("The application defines project paths, the current district count, map coverage, indicator groups, color scales, and human-readable labels. Streamlit cache decorators prevent repeated disk reads during normal interaction.", s["body"]),
              P("ROOT -> project folder\nPROCESSED -> data/processed\nRAW -> data/raw\nREPORTS -> reports\nMAP_PATH -> local GeoJSON", s["code"]),
              P("load_csv() reads a processed CSV. load_geojson() reads local boundaries and creates normalized dashboard keys. get_tables() loads the district master, education, healthcare, features, dictionary, inventory, and report tables into one dictionary.", s["body"]),
              heading("6.2 Formatting and safeguards", s, 2),
              P("normalize_name() produces comparison keys. hidden_column() prevents excluded digital-connectivity fields from appearing. humanize() converts machine column names to readable labels. period_for() attaches the relevant source period. friendly_table() prepares tables for display without changing the underlying analytical data.", s["body"]),
              heading("6.3 Maps and visual styling", s, 2),
              P("render_map() joins a selected metric to normalized GeoJSON keys and uses direction-aware color scales. The historical Banas Kantha polygon receives a special key so it cannot masquerade as either current district. style_figure() gives Plotly charts a consistent visual system.", s["body"]),
              heading("6.4 Page renderers", s, 2)]
    renderers = [
        ["Function", "Responsibility"],
        ["render_home()", "Statewide overview and headline context."],
        ["render_gap_finder()", "School and health facility review with district/type filters."],
        ["render_district_profile()", "Single-district multi-source explanation."],
        ["render_gap_analysis()", "One-indicator district comparison and map."],
        ["pca_results() / render_patterns()", "Exploratory PCA and loading interpretation."],
        ["render_data_quality()", "Inventory, quality reports, raw/processed table exploration, and downloads."],
    ]
    story += [table(renderers, [58*mm, 101*mm], s),
              heading("6.5 Pipeline scripts", s, 2),
              P("collect_datasets.py handles HTTP retries, API-key redaction, paging, workbook extraction, and inventory writing. validate_datasets.py creates safe column names, numeric conversions, missing-token reports, duplicate and outlier reports, district matching, and coverage summaries. build_analytical_datasets.py assembles sector-specific tables. run_eda.py generates figures and narrative summaries. build_features.py creates documented derived indicators and a feature dictionary.", s["body"]),
              heading("6.6 Launcher and server operations", s, 2),
              P("Start_Nirmanastra.bat tests whether the project Python can really execute before using it. launcher.pyw checks interpreter usability, verifies that Streamlit is installed, launches the server, polls its health endpoint, opens the browser, and can stop only the process it started. Run_Nirmanastra_Server.cmd provides a headless command and redirects logs to reports/.", s["body"])]

    story += [PageBreak(), heading("7. Data-quality safeguards", s)]
    safeguards = [
        ["Risk", "Safeguard"],
        ["Missing interpreted as zero", "Missing remains missing; explicit zero remains zero."],
        ["Historical boundary forced into current district", "Lineage fields and boundary-ambiguous status prevent allocation."],
        ["Invalid NFHS percentages", "Flagged in reports; invalid analytical cells are set missing while raw values remain."],
        ["Duplicate UDISE records", "Reported separately; not silently deleted."],
        ["Outliers treated as errors", "IQR flags are review signals only and remain in the data."],
        ["Mixed reference years", "Reference period columns and labels remain attached to indicators."],
        ["Partial road data ranked as complete", "Road extract is labeled partial and excluded from full ranking."],
        ["Root CSV compatibility copies drift", "SHA-256 integrity test compares them with data/raw."],
    ]
    story += [table(safeguards, [59*mm, 100*mm], s),
              P("The project currently validates 13 raw CSV datasets. Its reports document missing cells, invalid values, duplicate groups, outliers, district matches, source periods, and coverage.", s["body"])]

    story += [PageBreak(), heading("8. Setup, launch, and testing", s),
              heading("8.1 First-time setup", s, 2),
              P("python -m venv .venv\n.\\.venv\\Scripts\\Activate.ps1\npython -m pip install -r requirements.txt", s["code"]),
              P("Notebook users additionally run: python -m pip install -r requirements-notebooks.txt", s["body"]),
              heading("8.2 Start options", s, 2),
              P("Interactive launcher: double-click Start_Nirmanastra.bat\nDirect command: .\\.venv\\Scripts\\python -m streamlit run app.py\nHeadless command: Run_Nirmanastra_Server.cmd\nLocal URL: http://127.0.0.1:8501", s["code"]),
              heading("8.3 Rebuild the analytical outputs", s, 2),
              P("python scripts/validate_datasets.py\npython scripts/build_analytical_datasets.py\npython scripts/run_eda.py\npython scripts/build_features.py", s["code"]),
              heading("8.4 Run integrity tests", s, 2),
              P(".\\.venv\\Scripts\\python -m unittest discover -s tests -v", s["code"])]

    story += [PageBreak(), heading("9. Changes completed in November 2026", s)]
    changes = [
        ["Change", "Why it was needed", "Result"],
        ["Rebuilt .venv on Python 3.12", "The copied environment pointed to a deleted C:\\Users\\HP Python path.", "Dashboard now has a local working environment; old environment kept as a recoverable backup."],
        ["Launcher health checks", "File existence alone did not prove the interpreter worked.", "The launcher executes a real interpreter check and reports missing Streamlit clearly."],
        ["Batch fallback", "Start_Nirmanastra.bat previously selected the stale environment and exited.", "It now verifies the environment and falls back to installed Python."],
        ["Dependency split", "Dashboard installation unnecessarily pulled the entire Jupyter stack.", "requirements.txt is runtime-focused; notebook packages are optional in requirements-notebooks.txt."],
        ["Integrity tests", "Critical outputs and duplicate compatibility files had no automated guard.", "Three tests verify required files, 34 unique districts, and matching SHA-256 hashes."],
        ["Git initialization", "The project had no version-control safety net.", "A main branch and expanded ignore rules were created; no user data was deleted."],
        ["Headless server command", "Tool-launched server processes could exit with their parent session.", "A stable command file writes stdout/stderr logs and supports independent Windows task launch."],
        ["Documentation updates", "Setup behavior and canonical paths were implicit.", "README now explains portability, tests, canonical raw data, optional notebooks, and background start."],
    ]
    story += [table(changes, [38*mm, 59*mm, 62*mm], s),
              P("No raw source file was deleted or overwritten during these stability changes.", s["callout"])]

    story += [PageBreak(), heading("10. Limitations and responsible interpretation", s)]
    for text in [
        "Current population denominators are unavailable in a compatible geography for all 34 districts.",
        "District-level hospital beds and healthcare workforce are not available in the verified collected series.",
        "Recent district-level school infrastructure is limited; much of the comparable detail ends in 2019-20.",
        "NFHS-5 is a survey dataset, not a facility-capacity register.",
        "Health Dynamics 2024-25 is marked draft and predates the Vav-Tharad split.",
        "The map cannot draw separate current boundaries for Banaskantha and Vav-Tharad.",
        "PCA explains patterns but does not create an official infrastructure or adequacy index.",
        "Counts are not automatically comparable across districts without population or need denominators.",
    ]: story.append(bullet(text, s))
    story.append(P("Use the dashboard to identify questions and evidence gaps, then validate with the responsible department before making operational or funding decisions.", s["callout"]))

    story += [PageBreak(), heading("11. Recommended roadmap", s)]
    roadmap = [
        ["Priority", "Improvement", "Expected value"],
        ["1", "Modularize app.py into data, charts, components, and page modules", "Simpler testing and safer changes."],
        ["2", "Add district-to-district comparison", "Faster evidence-based comparison of 2-4 districts."],
        ["3", "Add freshness and confidence badges", "Users immediately see period, completeness, and source status."],
        ["4", "Build a transparent sector-specific priority engine", "Explainable review score without mixing incompatible years or units."],
        ["5", "Add sensitivity analysis", "Shows whether rankings change when weights change."],
        ["6", "Add budget scenario planner", "Converts review signals into explicit, user-controlled allocation scenarios."],
        ["7", "Generate district briefs", "Downloadable evidence packs with sources and warnings."],
        ["8", "Add continuous integration", "Runs tests and data-schema checks automatically."],
    ]
    story += [table(roadmap, [18*mm, 72*mm, 69*mm], s),
              P("Predictive machine learning should wait until a defensible multi-year district panel and a clearly defined target variable exist. For the current 34-row cross-section, explainable scoring and uncertainty analysis are more appropriate than a black-box forecast.", s["callout"])]

    story += [PageBreak(), heading("12. Glossary and command reference", s)]
    glossary = [
        ["Term", "Meaning"],
        ["Canonical raw data", "The authoritative project copy stored in data/raw."],
        ["Processed copy", "A normalized analytical copy that does not replace the source."],
        ["District lineage", "The relationship between historical and current district boundaries."],
        ["Coverage percentage", "Facilities reporting a feature divided by the source-provided eligible total."],
        ["IQR flag", "A statistical unusual-value marker, not proof of error."],
        ["PCA", "A descriptive dimensionality-reduction technique for exploring correlated indicators."],
        ["Streamlit", "The Python web framework used for the local interactive dashboard."],
        ["Data confidence", "A future score reflecting completeness, age, boundary fit, and source status."],
    ]
    story += [table(glossary, [45*mm, 114*mm], s),
              heading("Quick command card", s, 2),
              P("# Start dashboard\n.\\.venv\\Scripts\\python -m streamlit run app.py\n\n# Run tests\n.\\.venv\\Scripts\\python -m unittest discover -s tests -v\n\n# Full data pipeline\n.\\.venv\\Scripts\\python scripts\\validate_datasets.py\n.\\.venv\\Scripts\\python scripts\\build_analytical_datasets.py\n.\\.venv\\Scripts\\python scripts\\run_eda.py\n.\\.venv\\Scripts\\python scripts\\build_features.py", s["code"]),
              P("End of English project guide.", s["small"])]
    return story


def hinglish_story():
    s = styles(); story = []
    title_page(story, s, "Complete project aur code explanation", "HINGLISH EDITION",
               "Gujarat education aur healthcare district dashboard ka practical guide - basic concept se lekar data pipeline, code, limitations aur future roadmap tak.")
    add_contents(story, s, "Hinglish")

    story += [heading("1. Project ka purpose aur scope", s),
              P("Nirmanastra ek local Streamlit dashboard aur reproducible data project hai jo Gujarat ke district-level education aur healthcare data ko ek jagah laata hai. Different official sources ke years, definitions aur district boundaries alag hain; project un differences ko hide nahi karta, clearly show karta hai.", s["body"]),
              heading("Ye problem kya solve karta hai?", s, 2)]
    for text in [
        "Official data alag catalogues, PDFs, Excel files aur APIs mein distributed hota hai.",
        "Same district ka naam different spelling mein aa sakta hai ya purani boundary ko represent kar sakta hai.",
        "Blank value, reported zero aur unmatched historical district teen alag situations hain.",
        "Education aur health indicators alag years ke hain, isliye unko blindly combine nahi karna chahiye.",
        "User ko readable district profile, comparison, map aur source trail ek jagah chahiye.",
    ]: story.append(bullet(text, s))
    story += [heading("Kaun use kar sakta hai?", s, 2),
              P("Students, researchers, planners, policy teams aur reviewers is dashboard ko descriptive evidence explore karne ke liye use kar sakte hain. Ye hospital certification, causal model ya automatic funding authority nahi hai.", s["body"]),
              heading("Current scope", s, 2)]
    for text in [
        "Geography: 34 current Gujarat districts, legacy boundaries ke explicit handling ke saath.",
        "Sectors: school facilities, enrolment, public health facilities, selected service coverage aur health outcomes.",
        "Digital connectivity intentionally analysis se excluded hai.",
        "Road data sirf partial context hai; complete district ranking nahi.",
        "Project descriptive hai; correlation ko causation nahi maana gaya.",
    ]: story.append(bullet(text, s))

    story += [PageBreak(), heading("2. Data sources aur geography", s),
              P("Har source ka original period aur meaning preserve hota hai. data_inventory.csv source URL, date, geography, unit aur limitation record karta hai. Raw files audit ke liye safe rehti hain aur dashboard processed copies use karta hai.", s["body"]),
              table(DATA_ROWS_HI, [48*mm, 35*mm, 76*mm], s),
              heading("District lineage important kyu hai?", s, 2),
              P("Vav-Tharad 2025 mein Banaskantha se bana. Purane records pre-split Banaskantha ko describe karte hain. Nirmanastra historical value ko current Banaskantha aur Vav-Tharad mein guess karke divide nahi karta. Aise fields missing ya boundary-ambiguous rehte hain.", s["body"]),
              P("Map mein 33 pre-split polygons hain. Old Banas Kantha area historical/unassigned dikhaya jata hai; fake Vav-Tharad boundary invent nahi hoti. Exact current-district map comparison 32 districts cover karta hai.", s["callout"]),
              heading("Missing aur zero ka difference", s, 2),
              P("Zero tab hai jab source ne explicitly 0 report kiya. Missing tab hai jab usable value nahi mili, district match nahi hua, ya value invalid thi. Missing ko zero banana false gap create karega, isliye code dono ko alag rakhta hai.", s["body"])]

    story += [PageBreak(), heading("3. End-to-end data pipeline", s)]
    pipeline = [
        ["Stage", "Main code", "Kya hota hai"],
        ["1. Collection", "scripts/collect_datasets.py", "Official files download/copy karta hai, Gujarat rows extract karta hai aur inventory likhta hai."],
        ["2. Validation", "scripts/validate_datasets.py", "Missing, duplicate, invalid range, outlier, district match aur source year checks karta hai."],
        ["3. Analytical tables", "scripts/build_analytical_datasets.py", "Education aur healthcare district profiles banata hai, periods aur warnings preserve karta hai."],
        ["4. EDA", "scripts/run_eda.py", "Summary statistics, relationships, distributions aur missingness figures banata hai."],
        ["5. Features", "scripts/build_features.py", "Coverage percentages, log transforms, z-scores aur feature dictionary banata hai."],
        ["6. Dashboard", "app.py", "Processed tables load karke interactive UI render karta hai."],
    ]
    story += [table(pipeline, [29*mm, 48*mm, 82*mm], s),
              heading("Reproducibility rule", s, 2),
              P("Raw CSV unchanged rehti hain. Validation processed copies aur reports banata hai. Missing values impute nahi hoti, outliers silently remove nahi hote, aur invalid NFHS values audit report mein preserved rehti hain.", s["body"]),
              P("Official source -> data/raw -> validation reports + data/processed -> EDA/features -> Streamlit dashboard", s["code"])]

    story += [PageBreak(), heading("4. Folder aur file architecture", s)]
    folders = [
        ["Path", "Purpose"],
        ["data/raw/", "Canonical source CSV aur GeoJSON files; audit inputs."],
        ["data/source_files/", "Available original supporting workbooks."],
        ["data/processed/", "Cleaned copies, analytical tables, features aur dictionary."],
        ["reports/", "Quality summaries, coverage, gaps, figures aur server logs."],
        ["notebooks/", "Collection, validation, EDA aur feature engineering ke documented stages."],
        ["scripts/", "Executable pipeline code aur PDF generator."],
        ["tests/", "Required outputs, district count aur duplicate-copy integrity tests."],
        ["app.py", "Main Streamlit dashboard presentation layer."],
        ["launcher.pyw", "Windows GUI - start, open, health check aur stop."],
        ["Start_Nirmanastra.bat", "Double-click entry point with stale-environment check."],
        ["Run_Nirmanastra_Server.cmd", "Headless server command aur log redirection."],
    ]
    story += [table(folders, [55*mm, 104*mm], s),
              P("Backward compatibility ke liye kuch identical CSV root mein bhi hain. Canonical location data/raw hai; automated test mismatch detect karta hai.", s["callout"])]

    story += [PageBreak(), heading("5. Dashboard pages aur user workflow", s)]
    pages = [
        ["Page", "User kya kar sakta hai"],
        ["District needs", "School gaps aur medical facility records review; zero-first aur missing-aware view."],
        ["Overview", "Statewide metrics, charts, coverage aur map context."],
        ["District profile", "Ek district ka education, facilities, outcomes, periods aur warnings."],
        ["Indicator comparison", "Ek defined indicator par valid-district median ke against comparison."],
        ["Index & patterns", "Selected school facility variables ka exploratory PCA."],
        ["Data quality & sources", "Inventory, reports, source rows, search aur CSV downloads."],
    ]
    story += [table(pages, [43*mm, 116*mm], s), heading("Recommended workflow", s, 2)]
    for text in [
        "District needs se review candidates identify karo.",
        "District profile mein multi-source detail samjho.",
        "Indicator comparison mein sirf ek clearly defined measure compare karo.",
        "Value interpret karne se pehle source year aur missing warning dekho.",
        "Data quality page se result ko original source tak trace karo.",
    ]: story.append(bullet(text, s))

    story += [PageBreak(), heading("6. Code explanation", s),
              heading("6.1 app.py - configuration aur loading", s, 2),
              P("app.py project paths, district counts, indicator groups, color scales aur labels define karta hai. Streamlit cache decorators repeated disk reads ko reduce karte hain.", s["body"]),
              P("ROOT -> project folder\nPROCESSED -> data/processed\nRAW -> data/raw\nREPORTS -> reports\nMAP_PATH -> local GeoJSON", s["code"]),
              P("load_csv() processed CSV read karta hai. load_geojson() local boundary file read karke normalized dashboard keys banata hai. get_tables() master, education, healthcare, features, dictionary, inventory aur reports ko ek dictionary mein load karta hai.", s["body"]),
              heading("6.2 Formatting aur safety helpers", s, 2),
              P("normalize_name() comparison key banata hai. hidden_column() excluded digital fields hide karta hai. humanize() machine column ko readable label banata hai. period_for() source period attach karta hai. friendly_table() display-friendly copy banata hai.", s["body"]),
              heading("6.3 Map aur chart logic", s, 2),
              P("render_map() metric ko normalized GeoJSON keys se join karta hai aur direction-aware colors use karta hai. Historical Banas Kantha ka special key usko current district banne se rokta hai. style_figure() Plotly charts ko consistent design deta hai.", s["body"]),
              heading("6.4 Main page functions", s, 2)]
    renderers = [
        ["Function", "Responsibility"],
        ["render_home()", "State overview aur headline context."],
        ["render_gap_finder()", "School/health facility filters aur gap review."],
        ["render_district_profile()", "Selected district ka multi-source explanation."],
        ["render_gap_analysis()", "Single-indicator comparison aur map."],
        ["pca_results() / render_patterns()", "Exploratory PCA aur loadings."],
        ["render_data_quality()", "Inventory, reports, raw/processed tables aur downloads."],
    ]
    story += [table(renderers, [58*mm, 101*mm], s),
              heading("6.5 Pipeline scripts", s, 2),
              P("collect_datasets.py HTTP retries, API key redaction, pagination aur workbook extraction handle karta hai. validate_datasets.py safe column names, numeric conversion, missing tokens, duplicates, outliers aur district matching report karta hai. build_analytical_datasets.py sector tables assemble karta hai. run_eda.py charts aur narrative summary banata hai. build_features.py derived indicators aur feature dictionary banata hai.", s["body"]),
              heading("6.6 Launcher aur server", s, 2),
              P("Start_Nirmanastra.bat actual Python health check karta hai. launcher.pyw interpreter verify karta hai, Streamlit availability check karta hai, server launch karta hai, health poll karta hai, browser open karta hai aur sirf apna process stop karta hai. Run_Nirmanastra_Server.cmd headless start aur logs provide karta hai.", s["body"])]

    story += [PageBreak(), heading("7. Data-quality safeguards", s)]
    safeguards = [
        ["Risk", "Protection"],
        ["Missing ko zero samajhna", "Missing missing hi rehta hai; reported zero alag rehta hai."],
        ["Old boundary ko current district mein force karna", "Lineage aur boundary-ambiguous flags allocation rokte hain."],
        ["Invalid NFHS percentages", "Reports mein flags; analytical copy mein invalid cells missing."],
        ["Duplicate UDISE records", "Separate report; silently delete nahi hote."],
        ["Outlier ko error samajhna", "IQR sirf review flag hai; value retained hai."],
        ["Different years mix karna", "Reference periods columns aur labels mein attached hain."],
        ["Partial road data ko full ranking banana", "Road extract partial label ke saath hi show hota hai."],
        ["Root/raw CSV drift", "SHA-256 test canonical data/raw se compare karta hai."],
    ]
    story += [table(safeguards, [59*mm, 100*mm], s),
              P("Project 13 raw CSV datasets validate karta hai aur missing cells, invalid values, duplicates, outliers, district matching, source periods aur coverage document karta hai.", s["body"])]

    story += [PageBreak(), heading("8. Setup, launch aur testing", s),
              heading("8.1 First setup", s, 2),
              P("python -m venv .venv\n.\\.venv\\Scripts\\Activate.ps1\npython -m pip install -r requirements.txt", s["code"]),
              P("Notebooks ke liye extra command: python -m pip install -r requirements-notebooks.txt", s["body"]),
              heading("8.2 Start options", s, 2),
              P("Launcher: Start_Nirmanastra.bat double-click\nDirect: .\\.venv\\Scripts\\python -m streamlit run app.py\nHeadless: Run_Nirmanastra_Server.cmd\nURL: http://127.0.0.1:8501", s["code"]),
              heading("8.3 Data pipeline", s, 2),
              P("python scripts/validate_datasets.py\npython scripts/build_analytical_datasets.py\npython scripts/run_eda.py\npython scripts/build_features.py", s["code"]),
              heading("8.4 Tests", s, 2),
              P(".\\.venv\\Scripts\\python -m unittest discover -s tests -v", s["code"])]

    story += [PageBreak(), heading("9. November 2026 mein kiye gaye changes", s)]
    changes = [
        ["Change", "Problem", "Result"],
        ["Python 3.12 .venv rebuild", "Copied venv deleted C:\\Users\\HP Python ko point kar rahi thi.", "Working local environment; old venv backup mein safe."],
        ["Launcher health checks", "File exist thi par interpreter run nahi hota tha.", "Real execution check aur clear dependency error."],
        ["Batch fallback", "Stale venv select karke launcher silently exit karta tha.", "Validation ke baad installed Python fallback."],
        ["Dependency split", "Dashboard ke saath full Jupyter install ho raha tha.", "Runtime requirements alag, notebooks optional."],
        ["Integrity tests", "Critical outputs aur duplicate files ke guards nahi the.", "3 tests: required files, 34 districts, SHA-256 equality."],
        ["Git initialization", "Version-control safety net nahi tha.", "main branch aur ignore rules; user data delete nahi hua."],
        ["Headless server command", "Parent session end hone par server exit ho sakta tha.", "Dedicated command, logs aur independent Windows task support."],
        ["README updates", "Portable setup aur canonical paths implicit the.", "Repair, tests, raw path, optional notebooks aur background start documented."],
    ]
    story += [table(changes, [38*mm, 59*mm, 62*mm], s),
              P("Stability changes ke time koi raw source data delete ya overwrite nahi hua.", s["callout"])]

    story += [PageBreak(), heading("10. Limitations aur responsible use", s)]
    for text in [
        "All 34 districts ke liye compatible current population denominator available nahi hai.",
        "Verified district-level hospital beds aur healthcare workforce series nahi mili.",
        "Comparable recent school infrastructure detail limited hai; major series 2019-20 tak hai.",
        "NFHS-5 survey hai, facility-capacity register nahi.",
        "Health Dynamics 2024-25 draft hai aur Vav-Tharad split se pehle ki geography use karta hai.",
        "Map separate current Banaskantha aur Vav-Tharad shapes draw nahi kar sakta.",
        "PCA patterns explore karta hai; official adequacy index nahi banata.",
        "Population/need denominator ke bina raw counts automatically comparable nahi hote.",
    ]: story.append(bullet(text, s))
    story.append(P("Dashboard question aur evidence gap identify karne ke liye use karo. Operational ya funding decision se pehle responsible department se validation zaroori hai.", s["callout"]))

    story += [PageBreak(), heading("11. Recommended roadmap", s)]
    roadmap = [
        ["Priority", "Improvement", "Benefit"],
        ["1", "app.py ko data, charts, components aur pages modules mein split karna", "Testing aur maintenance simple hogi."],
        ["2", "2-4 district comparison", "Direct evidence comparison fast hogi."],
        ["3", "Freshness aur confidence badges", "Year, completeness aur source status instantly visible."],
        ["4", "Transparent sector-wise priority engine", "Explainable review score without incompatible mixing."],
        ["5", "Sensitivity analysis", "Weights change hone par result stability dikhegi."],
        ["6", "Budget scenario planner", "User-controlled allocation scenarios."],
        ["7", "Downloadable district brief", "Source aur warning ke saath evidence pack."],
        ["8", "Continuous integration", "Automatic tests aur schema checks."],
    ]
    story += [table(roadmap, [18*mm, 72*mm, 69*mm], s),
              P("Predictive ML tab add karna better hoga jab reliable multi-year district panel aur clear target variable mile. Current 34-row cross-section ke liye transparent scoring aur uncertainty analysis black-box forecast se zyada defensible hai.", s["callout"])]

    story += [PageBreak(), heading("12. Glossary aur command reference", s)]
    glossary = [
        ["Term", "Simple meaning"],
        ["Canonical raw data", "data/raw mein project ki authoritative source copy."],
        ["Processed copy", "Normalized analytical copy; source replace nahi karti."],
        ["District lineage", "Historical aur current district boundary ka relation."],
        ["Coverage percentage", "Feature-reporting facilities / eligible source total."],
        ["IQR flag", "Statistically unusual value ka review marker; error proof nahi."],
        ["PCA", "Correlated indicators ke patterns explore karne ki technique."],
        ["Streamlit", "Local interactive dashboard ka Python web framework."],
        ["Data confidence", "Future score: completeness, age, boundary fit aur source status."],
    ]
    story += [table(glossary, [45*mm, 114*mm], s),
              heading("Quick commands", s, 2),
              P("# Dashboard start\n.\\.venv\\Scripts\\python -m streamlit run app.py\n\n# Tests\n.\\.venv\\Scripts\\python -m unittest discover -s tests -v\n\n# Full pipeline\n.\\.venv\\Scripts\\python scripts\\validate_datasets.py\n.\\.venv\\Scripts\\python scripts\\build_analytical_datasets.py\n.\\.venv\\Scripts\\python scripts\\run_eda.py\n.\\.venv\\Scripts\\python scripts\\build_features.py", s["code"]),
              P("Hinglish project guide yahan complete hoti hai.", s["small"])]
    return story


def build():
    english_path = OUTPUT / "Nirmanastra_Complete_Project_Guide_English.pdf"
    hinglish_path = OUTPUT / "Nirmanastra_Complete_Project_Guide_Hinglish.pdf"
    GuideDocTemplate(str(english_path), "Nirmanastra Complete Project Guide - English").build(english_story())
    GuideDocTemplate(str(hinglish_path), "Nirmanastra Complete Project Guide - Hinglish").build(hinglish_story())
    print(english_path)
    print(hinglish_path)


if __name__ == "__main__":
    build()
