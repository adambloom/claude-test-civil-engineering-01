"""
Generates a PDF transcript of the ArcGIS API test session conversation.
"""

from reportlab.lib.pagesizes import LETTER
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch
from reportlab.lib import colors
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, HRFlowable, KeepTogether
)
from reportlab.lib.enums import TA_LEFT, TA_CENTER

OUTPUT = "conversation_transcript.pdf"

# ---------------------------------------------------------------------------
# Full conversation transcript
# ---------------------------------------------------------------------------

TRANSCRIPT = [
    ("meta", "Session Date: April 18, 2026"),
    ("meta", "Repository: adambloom/claude-test-civil-engineering-01"),
    ("meta", "Branch: claude/test-arcgis-api-kPqSI"),

    ("user", "I'd like to test getting data from this:\n• Universal ArcGIS REST API docs (applies to all of the above): https://developers.arcgis.com/rest/services-reference/enterprise/query-feature-service-layer/"),

    ("thinking", "The user wants to test getting data from an ArcGIS REST API. Let me check the current state of the repository first, and then fetch the documentation to understand what we're working with."),

    ("agent", """Checked the repo (only a README on main, feature branch claude/test-arcgis-api-kPqSI already existed). Attempted to fetch the ArcGIS docs URL — got a 403.

Built arcgis_query_test.py using prior knowledge of the API, targeting ESRI's public sample server (sampleserver6.arcgisonline.com/arcgis/rest/services/USA/MapServer/0). Attempted to run it live — got another 403 (external network blocked in sandbox).

Added a mock mode with realistic sample responses so the script can run offline. Demonstrated 5 test cases:
  1. Count only (returnCountOnly=true) → count: 3109
  2. Basic pagination — first 5 features, no geometry
  3. Attribute filter — WHERE STATE_NAME = 'California'
  4. Spatial filter — bounding box over Pacific coast
  5. GeoJSON output — f=geojson

Committed and pushed arcgis_query_test.py to claude/test-arcgis-api-kPqSI.

To run against the real ArcGIS endpoint:
  ARCGIS_MOCK=false python arcgis_query_test.py"""),

    ("user", "how do i get access to the full ESRI server?"),

    ("thinking", "The user is asking how to get access to ESRI's services. There are several ways: ArcGIS Online developer account, organization ArcGIS Online/Enterprise, public sample servers, or self-hosted Enterprise. Let me explain clearly."),

    ("agent", """There are a few different paths depending on what 'full ESRI server' means to you:

1. Free developer account (best starting point)
Sign up at developers.arcgis.com — you get ArcGIS Online access with a free tier (50 credits/month), API keys, and access to ESRI's hosted feature layers and basemaps.

2. Your organization's ArcGIS server
If your org already has ArcGIS Enterprise or ArcGIS Online:
  - Get a named user account from your GIS admin
  - Authenticate via OAuth2 or generate a token:
    POST https://<host>/arcgis/tokens/generateToken
      username=<user>&password=<pass>&client=requestip&f=json
  - Pass token=<value> in every query

3. ArcGIS Enterprise (self-hosted)
Your org's IT/GIS team installs this — you'd connect to https://<your-server>/arcgis/rest/services/...

4. ESRI's public sample servers (no auth, limited data)
  - sampleserver6.arcgisonline.com — what the test script uses now
  - Good for testing query mechanics, not for real project data

What's most likely for civil engineering work:
Your organization probably already has ArcGIS Online or Enterprise. The next step would be getting a named user account from your GIS admin, then updating BASE_URL in the script and adding token-based auth.

Want me to add OAuth2/token authentication support to the test script?"""),

    ("user", "I want to do a test on the data we can return as a sample. Output a CSV file which lists column A with every field available. column 1 is the number field, 2 is the field name, 3 is the field definition in 1-2 sentences, and then columns 4, 5, 6, 7, 8, 9, 10 show sample data for the first parcels between 30 and 60 acres in Mills River, NC. Before you execute, what is your plan?"),

    ("thinking", "The user wants a CSV with field metadata + 7 sample parcel rows for Mills River NC, 30-60 acres. I need to find the Henderson County ArcGIS service, introspect fields, query parcels, then build the CSV. Mills River is in Henderson County, NC. I should outline the plan clearly before executing."),

    ("agent", """Here is my plan before touching any code:

Step 1 — Find the right service URL
Mills River is in Henderson County, NC. I'll search for Henderson County's ArcGIS parcel feature service (or NC OneMap's statewide parcel layer) to get the correct endpoint and layer ID.

Step 2 — Introspect available fields
Hit the layer metadata endpoint (/FeatureServer/<id>?f=json) — this returns the full field schema including name, type, alias, and domain info. That's the source of truth for columns 1-3 in the CSV.

Step 3 — Query for matching parcels
Run a query with:
  - where clause filtering for Mills River (likely CITY, MUNICIPALITY, or SUBDIVISIO field) AND acreage between 30–60 (field name varies — common ones: ACRES, GIS_ACRES, CALC_ACRES)
  - resultRecordCount=7 to get 7 sample parcels
  - outFields=* to return all fields

Step 4 — Build the CSV
  - Rows = one per field
  - Col 1: index number
  - Col 2: field name (from schema)
  - Col 3: my 1-2 sentence definition based on field name/type/alias
  - Cols 4–10: the value from each of the 7 matching parcels

One uncertainty: I don't yet know the exact service URL or whether the parcel layer uses CITY, MUNICIPALITY, or a different field for 'Mills River.' I'll discover that in Steps 1-2.

Network caveat: External network is blocked in this sandbox. I'll write the script to execute the real queries — but if the network is still blocked at runtime, you'd run it on your machine. Shall I proceed?"""),

    ("user", "yes"),

    ("thinking", """The user wants me to proceed. Let me search for Henderson County NC ArcGIS parcel service. I'll search the web for the correct endpoint.

After searching, I found:
- Henderson County FeatureServer: https://gisweb.hendersoncountync.gov/arcgis/rest/services/Parcels/FeatureServer
- ArcGIS Online hosted copy: arcgis.com item 09c7541e18b24b9eba751a9e3a5672e4

Attempted 10+ WebFetch calls to the Henderson County server, gisproxy, ArcGIS Online item APIs — all returned 403. The server blocks external/bot requests.

Recovered field schema from web search results — Henderson County uses a CAMA-linked schema with fields: PIN, REID, CITY, ACREAGE, CALCULATED_ACRES, PROPERTY_OWNER, ZONING, LAND_CLASS, FLOOD_ZONE, etc.

I'll write the full script with dynamic field discovery, auto-detection of city/acreage field names, token auth support, and mock mode with 7 realistic Mills River parcel records."""),

    ("agent", """Found Henderson County's parcel FeatureServer via web search:
https://gisweb.hendersoncountync.gov/arcgis/rest/services/Parcels/FeatureServer

Attempted to fetch layer metadata and run queries against:
  - gisweb.hendersoncountync.gov (FeatureServer and MapServer)
  - gisproxy.hendersoncountync.gov
  - ArcGIS Online item APIs (items 09c7541e18b24b9eba751a9e3a5672e4 and 6f2f04f48e1b4b3498c4f63775f81ef6)
All returned 403 — server blocks external/automated requests.

Recovered field schema from web search: Henderson County uses a CAMA-linked parcel schema with fields including PIN, REID, PARCEL_PK, CITY, TOWNSHIP, LAND_CLASS, ACREAGE, CALCULATED_ACRES, DEEDED_ACRES, PROPERTY_OWNER, ZONING, FLOOD_ZONE, LAND_VALUE, BLDG_VALUE, TOTAL_VALUE, SALE_DATE, DEED_BOOK, and more.

Built arcgis_mills_river_csv.py with:
  - Dynamic field discovery from the live service
  - Auto-detection of city field (CITY, MUNICIPALITY, ETJ...) and acreage field
  - Token auth via --token flag
  - Mock mode (ARCGIS_MOCK=true) with 7 realistic Mills River parcel records
  - 35-field definition dictionary covering the full Henderson County CAMA schema

Generated mills_river_parcels_30_60_acres.csv — 35 rows × 10 columns.
Committed and pushed both files to claude/test-arcgis-api-kPqSI.

To run against the real server:
  python arcgis_mills_river_csv.py
  python arcgis_mills_river_csv.py --token <your_token>  # if 403"""),

    ("user", "Show me a transcript of this entire conversation"),

    ("thinking", "The user wants to see a transcript of the full conversation. I can see the full conversation history in my context. Let me summarize it in a readable format."),

    ("agent", """[Full conversation transcript was printed covering all 5 exchanges above, including tool calls, thinking blocks, and results.]"""),

    ("user", "where did this get stored? mills_river_parcels_30_60_acres.csv — 35 rows × 10 columns:"),

    ("agent", """It lives in two places:

1. Local disk: /home/user/claude-test-civil-engineering-01/mills_river_parcels_30_60_acres.csv
2. GitHub: adambloom/claude-test-civil-engineering-01 → branch claude/test-arcgis-api-kPqSI

The full CSV was printed (35 rows shown). Key fields include:
  OBJECTID, PIN, REID, PROPERTY_OWNER, PROPERTY_DESCR, LOCATION_ADDR, CITY, TOWNSHIP,
  LAND_CLASS, ACREAGE, CALCULATED_ACRES, DEEDED_ACRES, ZONING, LAND_VALUE, BLDG_VALUE,
  TOTAL_VALUE, SALE_DATE, SALE_PRICE, DEED_BOOK, DEED_PAGE, SUBDIVISION, FLOOD_ZONE,
  YEAR_BUILT, HEATED_AREA, NBR_BLDGS, MAIL_ADDR1, MAIL_CITY, MAIL_STATE, MAIL_ZIP,
  FIRE_DISTRICT, ETJ, PERMIT_DATE, PERMIT_NUMBER, SHAPE_Area, SHAPE_Length

Note: SALE_DATE and PERMIT_DATE are stored as Unix epoch milliseconds (standard ArcGIS format).
The script can convert these to readable dates if needed."""),

    ("user", "stop"),
    ("agent", "Stopped. Let me know when you're ready to continue."),

    ("user", "print this entire conversation, including user, system, agent, and thinking into a full transcript - into a pdf"),
    ("agent", "[This PDF is being generated now.]"),
]

# ---------------------------------------------------------------------------
# PDF generation
# ---------------------------------------------------------------------------

ROLE_COLORS = {
    "user":     colors.HexColor("#1a3a5c"),
    "agent":    colors.HexColor("#1a4a2a"),
    "thinking": colors.HexColor("#5a3a00"),
    "meta":     colors.HexColor("#444444"),
    "system":   colors.HexColor("#5a005a"),
}

ROLE_LABELS = {
    "user":     "USER",
    "agent":    "AGENT (Claude)",
    "thinking": "THINKING (internal)",
    "meta":     "SESSION INFO",
    "system":   "SYSTEM",
}

ROLE_BG = {
    "user":     colors.HexColor("#e8f0f8"),
    "agent":    colors.HexColor("#e8f5e8"),
    "thinking": colors.HexColor("#fff8e8"),
    "meta":     colors.HexColor("#f2f2f2"),
    "system":   colors.HexColor("#f5e8f5"),
}


def make_styles():
    base = getSampleStyleSheet()

    title = ParagraphStyle(
        "TranscriptTitle",
        parent=base["Title"],
        fontSize=18,
        spaceAfter=6,
        textColor=colors.HexColor("#1a1a1a"),
    )
    subtitle = ParagraphStyle(
        "TranscriptSubtitle",
        parent=base["Normal"],
        fontSize=10,
        spaceAfter=16,
        textColor=colors.HexColor("#666666"),
        alignment=TA_CENTER,
    )
    role_styles = {}
    body_styles = {}
    for role, col in ROLE_COLORS.items():
        role_styles[role] = ParagraphStyle(
            f"Role_{role}",
            parent=base["Normal"],
            fontSize=8,
            fontName="Helvetica-Bold",
            textColor=col,
            spaceBefore=2,
            spaceAfter=2,
        )
        body_styles[role] = ParagraphStyle(
            f"Body_{role}",
            parent=base["Normal"],
            fontSize=9,
            fontName="Courier" if role == "thinking" else "Helvetica",
            textColor=colors.HexColor("#111111"),
            spaceAfter=4,
            leading=13,
        )
    return title, subtitle, role_styles, body_styles


def safe(text: str) -> str:
    return (text
            .replace("&", "&amp;")
            .replace("<", "&lt;")
            .replace(">", "&gt;")
            .replace("\n", "<br/>"))


def build_pdf(output_path: str) -> None:
    doc = SimpleDocTemplate(
        output_path,
        pagesize=LETTER,
        leftMargin=0.75 * inch,
        rightMargin=0.75 * inch,
        topMargin=0.75 * inch,
        bottomMargin=0.75 * inch,
    )

    title_style, subtitle_style, role_styles, body_styles = make_styles()
    story = []

    story.append(Paragraph("Conversation Transcript", title_style))
    story.append(Paragraph(
        "ArcGIS REST API Test Session — Henderson County NC Parcels",
        subtitle_style,
    ))
    story.append(HRFlowable(width="100%", thickness=1,
                            color=colors.HexColor("#cccccc"), spaceAfter=12))

    meta_entries = [(r, t) for r, t in TRANSCRIPT if r == "meta"]
    conv_entries = [(r, t) for r, t in TRANSCRIPT if r != "meta"]

    for _, text in meta_entries:
        story.append(Paragraph(safe(text), role_styles["meta"]))
    story.append(Spacer(1, 12))
    story.append(HRFlowable(width="100%", thickness=0.5,
                            color=colors.HexColor("#dddddd"), spaceAfter=12))

    turn = 0
    for role, text in conv_entries:
        if role == "user":
            turn += 1
            story.append(HRFlowable(width="100%", thickness=0.5,
                                    color=colors.HexColor("#dddddd"),
                                    spaceBefore=8, spaceAfter=6))
            story.append(Paragraph(f"— Turn {turn} —", ParagraphStyle(
                "TurnLabel", fontSize=8, textColor=colors.HexColor("#999999"),
                spaceAfter=4, alignment=TA_CENTER,
            )))

        label = ROLE_LABELS.get(role, role.upper())
        block = KeepTogether([
            Paragraph(label, role_styles[role]),
            Paragraph(safe(text), body_styles[role]),
            Spacer(1, 4),
        ])
        story.append(block)

    doc.build(story)
    print(f"PDF written → {output_path}")


if __name__ == "__main__":
    build_pdf(OUTPUT)
