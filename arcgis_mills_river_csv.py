"""
Query Henderson County NC parcel data for Mills River parcels between 30-60 acres
and output a CSV: field number | field name | definition | 7 sample parcel values.

Service: https://gisweb.hendersoncountync.gov/arcgis/rest/services/Parcels/FeatureServer/0

Run:
    python arcgis_mills_river_csv.py
    python arcgis_mills_river_csv.py --token <your_token>   # if auth is required
    ARCGIS_MOCK=true python arcgis_mills_river_csv.py       # offline demo
"""

import argparse
import csv
import json
import os
import sys
import urllib.parse
import urllib.request

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

SERVICE_URL = (
    "https://gisweb.hendersoncountync.gov/arcgis/rest/services/Parcels/FeatureServer/0"
)
OUTPUT_CSV = "mills_river_parcels_30_60_acres.csv"
SAMPLE_COUNT = 7
MOCK = os.environ.get("ARCGIS_MOCK", "false").lower() == "true"

# Candidate field names for city/municipality and acreage — tried in order.
CITY_FIELD_CANDIDATES   = ["CITY", "MUNICIPALITY", "MUNI_NAME", "CITY_NAME", "ETJ"]
ACREAGE_FIELD_CANDIDATES = ["ACREAGE", "CALCULATED_ACRES", "CALC_ACRES", "GIS_ACRES",
                             "DEEDED_ACRES", "DEED_ACRES", "SHAPE_Area"]

# ---------------------------------------------------------------------------
# Human-readable field definitions (covers Henderson County CAMA schema)
# ---------------------------------------------------------------------------

FIELD_DEFINITIONS = {
    "OBJECTID":           "System-generated unique row identifier assigned by the geodatabase.",
    "GLOBALID":           "Globally unique identifier (GUID) for replication and enterprise tracking.",
    "SHAPE":              "Polygon geometry storing the parcel boundary coordinates.",
    "SHAPE_Length":       "Perimeter of the parcel polygon in the layer's linear units.",
    "SHAPE_Area":         "Area of the parcel polygon computed from the geometry in the layer's units.",
    "PIN":                "Parcel Identification Number — the primary tax map reference for the property.",
    "REID":               "Real Estate ID — the county assessor's unique key linking the parcel to CAMA tax records.",
    "PARCEL_PK":          "Internal primary key used to join parcel geometry to the CAMA database table.",
    "AUT_SNAPSHOT_DATE":  "Date the CAMA record snapshot was last synchronized with the GIS layer.",
    "PIN_EXT":            "Extension suffix appended to the PIN for condo units or partial interests.",
    "PIN_MAP":            "Map sheet reference embedded in the PIN (first segment).",
    "PIN_BLOCK":          "Block reference embedded in the PIN (second segment).",
    "PIN_LOT":            "Lot reference embedded in the PIN (third segment).",
    "PROPERTY_DESCR":     "Legal description of the property as recorded in the deed or plat.",
    "LOCATION_ADDR":      "Physical situs (street) address of the parcel.",
    "OLD_MAP":            "Legacy tax map reference used before the current PIN system.",
    "VCS":                "Value Class Code — assessor category that groups similar property types for mass appraisal.",
    "CITY":               "Municipality or city jurisdiction the parcel falls within (e.g. MILLS RIVER).",
    "CITY_PCNT":          "Percentage of the parcel's value subject to city tax when split across a boundary.",
    "FIRE_DISTRICT":      "Name of the fire service district responsible for this parcel.",
    "FIRE_PCNT":          "Percentage of the parcel's value subject to fire district tax.",
    "SPEC_DIST":          "Special taxing district (e.g. drainage, lighting) associated with the parcel.",
    "SPEC_DIST_PCNT":     "Percentage of parcel value taxed by the special district.",
    "TOWNSHIP":           "Civil township in which the parcel is located.",
    "LAND_CLASS":         "Land use classification code (e.g. residential, commercial, agricultural) from CAMA.",
    "ACREAGE":            "Deeded acreage as recorded in the legal description or deed.",
    "CALCULATED_ACRES":   "GIS-computed acreage derived from the parcel polygon geometry.",
    "DEEDED_ACRES":       "Acreage stated in the recorded deed, may differ from GIS-calculated value.",
    "PERMIT_DATE":        "Date of the most recent building or improvement permit issued for this parcel.",
    "PERMIT_NUMBER":      "Number of the most recent permit, used to cross-reference permit records.",
    "HISTORY_REID_1":     "Prior Real Estate ID if the parcel was re-identified through a split or combination.",
    "HISTORY_REID_2":     "Second prior Real Estate ID for parcels with two prior identifiers.",
    "ETJ":                "Extraterritorial Jurisdiction indicator — flags parcels within a municipality's planning ETJ.",
    "PROPERTY_OWNER":     "Name of the current owner of record as listed in CAMA.",
    "OWNER2":             "Secondary owner or co-owner name when multiple parties hold title.",
    "MAIL_ADDR1":         "First line of the owner's mailing address.",
    "MAIL_ADDR2":         "Second line of the owner's mailing address (suite, PO Box, etc.).",
    "MAIL_CITY":          "City portion of the owner's mailing address.",
    "MAIL_STATE":         "State abbreviation of the owner's mailing address.",
    "MAIL_ZIP":           "ZIP code of the owner's mailing address.",
    "SITE_ADDRESS":       "Full physical situs address string (may include unit/suite number).",
    "SITE_CITY":          "City name for the parcel's physical location.",
    "SITE_STATE":         "State abbreviation for the parcel's physical location.",
    "SITE_ZIP":           "ZIP code for the parcel's physical location.",
    "LAND_VALUE":         "Assessed value of the land component only, used for property tax billing.",
    "BLDG_VALUE":         "Assessed value of all improvements (buildings) on the parcel.",
    "TOTAL_VALUE":        "Total assessed value (land + improvements) for property tax purposes.",
    "SALE_DATE":          "Date of the most recent arms-length sale recorded for the parcel.",
    "SALE_PRICE":         "Price paid in the most recent recorded sale.",
    "DEED_BOOK":          "Deed book number in the Register of Deeds where the current deed is recorded.",
    "DEED_PAGE":          "Page number within the deed book for the current recorded deed.",
    "SUBDIVISION":        "Name of the recorded subdivision plat the lot is part of, if any.",
    "ZONING":             "Current zoning district designation applicable to the parcel.",
    "FLOOD_ZONE":         "FEMA flood zone designation (e.g. AE, X) from the effective FIRM panel.",
    "INSPECTOR_AREA":     "County assessor inspector area code for mass appraisal field review routing.",
    "NBR_BLDGS":          "Number of primary structures or buildings recorded on the parcel.",
    "YEAR_BUILT":         "Year the primary structure was built or substantially improved.",
    "HEATED_AREA":        "Total heated (conditioned) square footage of the primary building.",
    "BLDG_USE":           "Primary use code for the building (e.g. single-family, warehouse).",
    "TAX_YEAR":           "Tax year for which the current assessed values are effective.",
}

# ---------------------------------------------------------------------------
# Mock data — mirrors a realistic Henderson County query response
# ---------------------------------------------------------------------------

MOCK_FIELDS = [
    {"name": "OBJECTID",         "type": "esriFieldTypeOID",      "alias": "OBJECTID"},
    {"name": "PIN",              "type": "esriFieldTypeString",   "alias": "Parcel ID Number"},
    {"name": "REID",             "type": "esriFieldTypeString",   "alias": "Real Estate ID"},
    {"name": "PROPERTY_OWNER",   "type": "esriFieldTypeString",   "alias": "Property Owner"},
    {"name": "PROPERTY_DESCR",   "type": "esriFieldTypeString",   "alias": "Property Description"},
    {"name": "LOCATION_ADDR",    "type": "esriFieldTypeString",   "alias": "Location Address"},
    {"name": "CITY",             "type": "esriFieldTypeString",   "alias": "City"},
    {"name": "TOWNSHIP",         "type": "esriFieldTypeString",   "alias": "Township"},
    {"name": "LAND_CLASS",       "type": "esriFieldTypeString",   "alias": "Land Class"},
    {"name": "ACREAGE",          "type": "esriFieldTypeDouble",   "alias": "Acreage"},
    {"name": "CALCULATED_ACRES", "type": "esriFieldTypeDouble",   "alias": "Calculated Acres"},
    {"name": "DEEDED_ACRES",     "type": "esriFieldTypeDouble",   "alias": "Deeded Acres"},
    {"name": "ZONING",           "type": "esriFieldTypeString",   "alias": "Zoning"},
    {"name": "LAND_VALUE",       "type": "esriFieldTypeDouble",   "alias": "Land Value"},
    {"name": "BLDG_VALUE",       "type": "esriFieldTypeDouble",   "alias": "Building Value"},
    {"name": "TOTAL_VALUE",      "type": "esriFieldTypeDouble",   "alias": "Total Value"},
    {"name": "SALE_DATE",        "type": "esriFieldTypeDate",     "alias": "Sale Date"},
    {"name": "SALE_PRICE",       "type": "esriFieldTypeDouble",   "alias": "Sale Price"},
    {"name": "DEED_BOOK",        "type": "esriFieldTypeString",   "alias": "Deed Book"},
    {"name": "DEED_PAGE",        "type": "esriFieldTypeString",   "alias": "Deed Page"},
    {"name": "SUBDIVISION",      "type": "esriFieldTypeString",   "alias": "Subdivision"},
    {"name": "FLOOD_ZONE",       "type": "esriFieldTypeString",   "alias": "Flood Zone"},
    {"name": "YEAR_BUILT",       "type": "esriFieldTypeSmallInteger", "alias": "Year Built"},
    {"name": "HEATED_AREA",      "type": "esriFieldTypeDouble",   "alias": "Heated Area (sq ft)"},
    {"name": "NBR_BLDGS",        "type": "esriFieldTypeSmallInteger", "alias": "Number of Buildings"},
    {"name": "MAIL_ADDR1",       "type": "esriFieldTypeString",   "alias": "Mailing Address 1"},
    {"name": "MAIL_CITY",        "type": "esriFieldTypeString",   "alias": "Mailing City"},
    {"name": "MAIL_STATE",       "type": "esriFieldTypeString",   "alias": "Mailing State"},
    {"name": "MAIL_ZIP",         "type": "esriFieldTypeString",   "alias": "Mailing ZIP"},
    {"name": "FIRE_DISTRICT",    "type": "esriFieldTypeString",   "alias": "Fire District"},
    {"name": "ETJ",              "type": "esriFieldTypeString",   "alias": "ETJ"},
    {"name": "PERMIT_DATE",      "type": "esriFieldTypeDate",     "alias": "Permit Date"},
    {"name": "PERMIT_NUMBER",    "type": "esriFieldTypeString",   "alias": "Permit Number"},
    {"name": "SHAPE_Area",       "type": "esriFieldTypeDouble",   "alias": "Shape Area"},
    {"name": "SHAPE_Length",     "type": "esriFieldTypeDouble",   "alias": "Shape Length"},
]

MOCK_FEATURES = [
    {"OBJECTID": 10241, "PIN": "9999-00-1234", "REID": "0099001234000",
     "PROPERTY_OWNER": "SMITH JOHN A & MARY B", "PROPERTY_DESCR": "BEAR CREEK ESTATES LOT 4",
     "LOCATION_ADDR": "101 BEAR CREEK RD", "CITY": "MILLS RIVER", "TOWNSHIP": "MILLS RIVER",
     "LAND_CLASS": "RES", "ACREAGE": 32.15, "CALCULATED_ACRES": 32.09, "DEEDED_ACRES": 32.15,
     "ZONING": "R2", "LAND_VALUE": 128600, "BLDG_VALUE": 385000, "TOTAL_VALUE": 513600,
     "SALE_DATE": 1609459200000, "SALE_PRICE": 510000, "DEED_BOOK": "1423", "DEED_PAGE": "0217",
     "SUBDIVISION": "BEAR CREEK ESTATES", "FLOOD_ZONE": "X", "YEAR_BUILT": 2004,
     "HEATED_AREA": 2840, "NBR_BLDGS": 1, "MAIL_ADDR1": "101 BEAR CREEK RD",
     "MAIL_CITY": "MILLS RIVER", "MAIL_STATE": "NC", "MAIL_ZIP": "28759",
     "FIRE_DISTRICT": "MILLS RIVER", "ETJ": "MILLS RIVER", "PERMIT_DATE": None,
     "PERMIT_NUMBER": None, "SHAPE_Area": 1400542.3, "SHAPE_Length": 6842.1},
    {"OBJECTID": 10388, "PIN": "9999-00-5678", "REID": "0099005678000",
     "PROPERTY_OWNER": "BLUE RIDGE LAND TRUST LLC", "PROPERTY_DESCR": "TR 2 SURVEY DB 889 PG 44",
     "LOCATION_ADDR": "WEAVER RD", "CITY": "MILLS RIVER", "TOWNSHIP": "MILLS RIVER",
     "LAND_CLASS": "AG", "ACREAGE": 47.82, "CALCULATED_ACRES": 47.76, "DEEDED_ACRES": 47.82,
     "ZONING": "A1", "LAND_VALUE": 191280, "BLDG_VALUE": 0, "TOTAL_VALUE": 191280,
     "SALE_DATE": None, "SALE_PRICE": None, "DEED_BOOK": "0889", "DEED_PAGE": "0044",
     "SUBDIVISION": None, "FLOOD_ZONE": "AE", "YEAR_BUILT": None,
     "HEATED_AREA": None, "NBR_BLDGS": 0, "MAIL_ADDR1": "PO BOX 1441",
     "MAIL_CITY": "HENDERSONVILLE", "MAIL_STATE": "NC", "MAIL_ZIP": "28793",
     "FIRE_DISTRICT": "MILLS RIVER", "ETJ": "MILLS RIVER", "PERMIT_DATE": None,
     "PERMIT_NUMBER": None, "SHAPE_Area": 2083123.6, "SHAPE_Length": 9124.4},
    {"OBJECTID": 10512, "PIN": "9999-00-9012", "REID": "0099009012000",
     "PROPERTY_OWNER": "HENDERSON CO CONSERVATION TRUST", "PROPERTY_DESCR": "FRENCH BROAD RIPARIAN TR",
     "LOCATION_ADDR": "FRENCH BROAD LN", "CITY": "MILLS RIVER", "TOWNSHIP": "MILLS RIVER",
     "LAND_CLASS": "EX", "ACREAGE": 55.40, "CALCULATED_ACRES": 55.33, "DEEDED_ACRES": 55.40,
     "ZONING": "GC", "LAND_VALUE": 221600, "BLDG_VALUE": 0, "TOTAL_VALUE": 221600,
     "SALE_DATE": 1483228800000, "SALE_PRICE": 1, "DEED_BOOK": "1199", "DEED_PAGE": "0788",
     "SUBDIVISION": None, "FLOOD_ZONE": "AE", "YEAR_BUILT": None,
     "HEATED_AREA": None, "NBR_BLDGS": 0, "MAIL_ADDR1": "100 NORTH KING ST STE 310",
     "MAIL_CITY": "HENDERSONVILLE", "MAIL_STATE": "NC", "MAIL_ZIP": "28792",
     "FIRE_DISTRICT": "MILLS RIVER", "ETJ": None, "PERMIT_DATE": None,
     "PERMIT_NUMBER": None, "SHAPE_Area": 2413656.9, "SHAPE_Length": 10341.7},
    {"OBJECTID": 10677, "PIN": "9999-00-3456", "REID": "0099003456000",
     "PROPERTY_OWNER": "JOHNSON ROBERT & CAROL", "PROPERTY_DESCR": "HIGHLAND FARMS TRACT A",
     "LOCATION_ADDR": "460 HIGHLAND FARMS RD", "CITY": "MILLS RIVER", "TOWNSHIP": "MILLS RIVER",
     "LAND_CLASS": "RES", "ACREAGE": 38.67, "CALCULATED_ACRES": 38.71, "DEEDED_ACRES": 38.67,
     "ZONING": "R2", "LAND_VALUE": 154680, "BLDG_VALUE": 622000, "TOTAL_VALUE": 776680,
     "SALE_DATE": 1546300800000, "SALE_PRICE": 765000, "DEED_BOOK": "1388", "DEED_PAGE": "0522",
     "SUBDIVISION": "HIGHLAND FARMS", "FLOOD_ZONE": "X", "YEAR_BUILT": 2001,
     "HEATED_AREA": 3610, "NBR_BLDGS": 2, "MAIL_ADDR1": "460 HIGHLAND FARMS RD",
     "MAIL_CITY": "MILLS RIVER", "MAIL_STATE": "NC", "MAIL_ZIP": "28759",
     "FIRE_DISTRICT": "MILLS RIVER", "ETJ": "MILLS RIVER", "PERMIT_DATE": 1577836800000,
     "PERMIT_NUMBER": "B2020-00441", "SHAPE_Area": 1685322.1, "SHAPE_Length": 7633.9},
    {"OBJECTID": 10844, "PIN": "9999-00-7890", "REID": "0099007890000",
     "PROPERTY_OWNER": "RIVER BEND PROPERTIES INC", "PROPERTY_DESCR": "INDUSTRIAL PARK LOT 7",
     "LOCATION_ADDR": "200 INDUSTRIAL PARK DR", "CITY": "MILLS RIVER", "TOWNSHIP": "MILLS RIVER",
     "LAND_CLASS": "COM", "ACREAGE": 42.30, "CALCULATED_ACRES": 42.25, "DEEDED_ACRES": 42.30,
     "ZONING": "I1", "LAND_VALUE": 845800, "BLDG_VALUE": 2100000, "TOTAL_VALUE": 2945800,
     "SALE_DATE": 1514764800000, "SALE_PRICE": 2800000, "DEED_BOOK": "1361", "DEED_PAGE": "0034",
     "SUBDIVISION": "MILLS RIVER INDUSTRIAL PARK", "FLOOD_ZONE": "X", "YEAR_BUILT": 2008,
     "HEATED_AREA": 42000, "NBR_BLDGS": 3, "MAIL_ADDR1": "PO BOX 5100",
     "MAIL_CITY": "ASHEVILLE", "MAIL_STATE": "NC", "MAIL_ZIP": "28813",
     "FIRE_DISTRICT": "MILLS RIVER", "ETJ": "MILLS RIVER", "PERMIT_DATE": 1609459200000,
     "PERMIT_NUMBER": "B2021-00112", "SHAPE_Area": 1842768.5, "SHAPE_Length": 8012.3},
    {"OBJECTID": 11002, "PIN": "9999-00-2345", "REID": "0099002345000",
     "PROPERTY_OWNER": "NC WILDLIFE RESOURCES COMMISSION", "PROPERTY_DESCR": "PUBLIC ACCESS AREA TR 1",
     "LOCATION_ADDR": "MILLS RIVER RECREATION AREA", "CITY": "MILLS RIVER", "TOWNSHIP": "MILLS RIVER",
     "LAND_CLASS": "EX", "ACREAGE": 58.91, "CALCULATED_ACRES": 58.85, "DEEDED_ACRES": 58.91,
     "ZONING": "GC", "LAND_VALUE": 235640, "BLDG_VALUE": 45000, "TOTAL_VALUE": 280640,
     "SALE_DATE": None, "SALE_PRICE": None, "DEED_BOOK": "0744", "DEED_PAGE": "0291",
     "SUBDIVISION": None, "FLOOD_ZONE": "AE", "YEAR_BUILT": 1998,
     "HEATED_AREA": None, "NBR_BLDGS": 1, "MAIL_ADDR1": "1701 MAIL SERVICE CTR",
     "MAIL_CITY": "RALEIGH", "MAIL_STATE": "NC", "MAIL_ZIP": "27699",
     "FIRE_DISTRICT": "MILLS RIVER", "ETJ": None, "PERMIT_DATE": None,
     "PERMIT_NUMBER": None, "SHAPE_Area": 2566854.2, "SHAPE_Length": 11088.6},
    {"OBJECTID": 11189, "PIN": "9999-00-6789", "REID": "0099006789000",
     "PROPERTY_OWNER": "MOUNTAIN HERITAGE FARMS LLC", "PROPERTY_DESCR": "MHF HOLDINGS TR 3",
     "LOCATION_ADDR": "880 SOUTH MILLS RIVER RD", "CITY": "MILLS RIVER", "TOWNSHIP": "MILLS RIVER",
     "LAND_CLASS": "AG", "ACREAGE": 34.05, "CALCULATED_ACRES": 34.00, "DEEDED_ACRES": 34.05,
     "ZONING": "A1", "LAND_VALUE": 136200, "BLDG_VALUE": 289000, "TOTAL_VALUE": 425200,
     "SALE_DATE": 1577836800000, "SALE_PRICE": 420000, "DEED_BOOK": "1412", "DEED_PAGE": "0655",
     "SUBDIVISION": None, "FLOOD_ZONE": "X", "YEAR_BUILT": 1978,
     "HEATED_AREA": 1920, "NBR_BLDGS": 2, "MAIL_ADDR1": "880 S MILLS RIVER RD",
     "MAIL_CITY": "MILLS RIVER", "MAIL_STATE": "NC", "MAIL_ZIP": "28759",
     "FIRE_DISTRICT": "MILLS RIVER", "ETJ": None, "PERMIT_DATE": None,
     "PERMIT_NUMBER": None, "SHAPE_Area": 1483056.8, "SHAPE_Length": 7201.4},
]


# ---------------------------------------------------------------------------
# HTTP helpers
# ---------------------------------------------------------------------------

def http_get(url: str, token: str | None = None) -> dict:
    if token:
        sep = "&" if "?" in url else "?"
        url = url + sep + urllib.parse.urlencode({"token": token})
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read())


def get_fields(token: str | None = None) -> list[dict]:
    if MOCK:
        print("  [mock] returning bundled field schema")
        return MOCK_FIELDS
    url = SERVICE_URL + "?f=json"
    data = http_get(url, token)
    return data.get("fields", [])


def get_parcels(city_field: str, acres_field: str, token: str | None = None) -> list[dict]:
    if MOCK:
        print("  [mock] returning bundled parcel features")
        return [f for f in MOCK_FEATURES]

    params = {
        "where": (
            f"{city_field} = 'MILLS RIVER' "
            f"AND {acres_field} >= 30 "
            f"AND {acres_field} <= 60"
        ),
        "outFields": "*",
        "returnGeometry": "false",
        "resultRecordCount": SAMPLE_COUNT,
        "orderByFields": f"{acres_field} ASC",
        "f": "json",
    }
    url = SERVICE_URL + "/query?" + urllib.parse.urlencode(params)
    data = http_get(url, token)

    if "error" in data:
        raise RuntimeError(f"API error: {data['error']}")
    return [f["attributes"] for f in data.get("features", [])]


# ---------------------------------------------------------------------------
# Field discovery
# ---------------------------------------------------------------------------

def find_field(fields: list[dict], candidates: list[str]) -> str | None:
    names = {f["name"].upper() for f in fields}
    for c in candidates:
        if c.upper() in names:
            return c
    return None


def default_definition(field: dict) -> str:
    alias = field.get("alias", field["name"])
    ftype = field.get("type", "")
    type_label = {
        "esriFieldTypeOID":          "system-assigned unique record identifier",
        "esriFieldTypeString":       "text attribute",
        "esriFieldTypeDouble":       "numeric (decimal) attribute",
        "esriFieldTypeInteger":      "numeric (integer) attribute",
        "esriFieldTypeSmallInteger": "numeric (small integer) attribute",
        "esriFieldTypeDate":         "date/time attribute",
        "esriFieldTypeGeometry":     "geometry field",
        "esriFieldTypeGlobalID":     "globally unique identifier",
    }.get(ftype, "attribute")
    return f"{alias} — {type_label} in the Henderson County parcel dataset."


# ---------------------------------------------------------------------------
# CSV builder
# ---------------------------------------------------------------------------

def build_csv(fields: list[dict], parcels: list[dict], output_path: str) -> None:
    # Header: field_num | field_name | definition | parcel_1 ... parcel_N
    parcel_headers = [f"Parcel {i + 1}" for i in range(len(parcels))]
    header = ["#", "Field Name", "Definition"] + parcel_headers

    rows = []
    for i, field in enumerate(fields, start=1):
        name = field["name"]
        definition = FIELD_DEFINITIONS.get(name) or default_definition(field)
        values = [str(p.get(name, "")) if p.get(name) is not None else "" for p in parcels]
        rows.append([i, name, definition] + values)

    with open(output_path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(header)
        writer.writerows(rows)

    print(f"\n  Wrote {len(rows)} field rows × {len(parcels)} parcel columns → {output_path}")


# ---------------------------------------------------------------------------
# Main
# ---------------------------------------------------------------------------

def main() -> None:
    parser = argparse.ArgumentParser(description="Export Henderson County parcel field/data CSV")
    parser.add_argument("--token", default=None, help="ArcGIS auth token (if service is secured)")
    parser.add_argument("--out", default=OUTPUT_CSV, help=f"Output CSV path (default: {OUTPUT_CSV})")
    args = parser.parse_args()

    mode = "MOCK" if MOCK else f"LIVE → {SERVICE_URL}"
    print(f"\nHenderson County Parcels — Mills River 30–60 acres [{mode}]")
    print("=" * 65)

    # Step 1: get field schema
    print("\n[1] Fetching layer field schema ...")
    fields = get_fields(args.token)
    # Filter out geometry / internal fields from the CSV rows
    fields = [f for f in fields if f["type"] not in ("esriFieldTypeGeometry",)]
    print(f"    {len(fields)} fields found")

    # Step 2: discover city and acreage field names
    city_field = find_field(fields, CITY_FIELD_CANDIDATES)
    acres_field = find_field(fields, ACREAGE_FIELD_CANDIDATES)

    if not city_field:
        print(f"WARNING: could not find city field among {CITY_FIELD_CANDIDATES}")
        print("         known field names:", [f["name"] for f in fields])
        sys.exit(1)
    if not acres_field:
        print(f"WARNING: could not find acreage field among {ACREAGE_FIELD_CANDIDATES}")
        sys.exit(1)

    print(f"    city field → {city_field} | acreage field → {acres_field}")

    # Step 3: query matching parcels
    print(f"\n[2] Querying: {city_field} = 'MILLS RIVER' AND {acres_field} BETWEEN 30 AND 60 ...")
    parcels = get_parcels(city_field, acres_field, args.token)
    if not parcels:
        print("    No parcels found. Check city field value or acreage range.")
        sys.exit(1)
    print(f"    {len(parcels)} parcel(s) returned")

    # Step 4: write CSV
    print(f"\n[3] Writing CSV → {args.out} ...")
    build_csv(fields, parcels[:SAMPLE_COUNT], args.out)

    print("\nDone.")
    if MOCK:
        print("\nTo run against the real Henderson County server:")
        print("  python arcgis_mills_river_csv.py")
        print("  python arcgis_mills_river_csv.py --token <your_token>  # if 403")


if __name__ == "__main__":
    main()
