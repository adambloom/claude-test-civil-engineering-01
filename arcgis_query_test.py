"""
Test querying ArcGIS Feature Service layers via the REST API.

Endpoint pattern:
  https://<host>/arcgis/rest/services/<folder>/<service>/FeatureServer/<layerId>/query

Uses ESRI's public sample server (no auth required) when MOCK=false.
Set MOCK=true (default) to run with bundled sample responses offline.

Key query parameters:
  where            - SQL WHERE clause, e.g. "STATE_NAME = 'California'"
  outFields        - comma-separated fields or "*" for all
  returnGeometry   - true/false
  geometryType     - esriGeometryEnvelope | esriGeometryPoint | esriGeometryPolygon
  geometry         - JSON envelope/point/polygon to filter by
  spatialRel       - esriSpatialRelIntersects | esriSpatialRelContains | ...
  inSR / outSR     - spatial reference WKIDs (e.g. 4326 = WGS84)
  resultOffset     - pagination start index
  resultRecordCount- max records per page
  returnCountOnly  - true to get just the feature count
  orderByFields    - e.g. "POP2000 DESC"
  f                - response format: json | geojson | html | csv
  token            - bearer token for secured services
"""

import json
import os
import urllib.parse
import urllib.request


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

BASE_URL = (
    "https://sampleserver6.arcgisonline.com/arcgis/rest/services"
    "/USA/MapServer/0/query"
)

# Set ARCGIS_MOCK=false in your environment to hit the real endpoint.
MOCK = os.environ.get("ARCGIS_MOCK", "true").lower() != "false"


# ---------------------------------------------------------------------------
# Sample responses (mirrors what the real service returns)
# ---------------------------------------------------------------------------

MOCK_RESPONSES = {
    "count": {
        "count": 3109
    },
    "basic": {
        "objectIdFieldName": "OBJECTID",
        "globalIdFieldName": "",
        "geometryType": "esriGeometryPolygon",
        "spatialReference": {"wkid": 4326, "latestWkid": 4326},
        "fields": [
            {"name": "OBJECTID", "type": "esriFieldTypeOID", "alias": "OBJECTID"},
            {"name": "NAME", "type": "esriFieldTypeString", "alias": "NAME"},
            {"name": "STATE_NAME", "type": "esriFieldTypeString", "alias": "STATE_NAME"},
            {"name": "POP2000", "type": "esriFieldTypeInteger", "alias": "POP2000"},
        ],
        "features": [
            {"attributes": {"OBJECTID": 1, "NAME": "Autauga", "STATE_NAME": "Alabama", "POP2000": 43671}},
            {"attributes": {"OBJECTID": 2, "NAME": "Baldwin", "STATE_NAME": "Alabama", "POP2000": 140415}},
            {"attributes": {"OBJECTID": 3, "NAME": "Barbour", "STATE_NAME": "Alabama", "POP2000": 29038}},
            {"attributes": {"OBJECTID": 4, "NAME": "Bibb", "STATE_NAME": "Alabama", "POP2000": 16798}},
            {"attributes": {"OBJECTID": 5, "NAME": "Blount", "STATE_NAME": "Alabama", "POP2000": 51024}},
        ],
        "exceededTransferLimit": False,
    },
    "california": {
        "objectIdFieldName": "OBJECTID",
        "fields": [
            {"name": "OBJECTID", "type": "esriFieldTypeOID"},
            {"name": "STATE_NAME", "type": "esriFieldTypeString"},
            {"name": "POP2000", "type": "esriFieldTypeInteger"},
        ],
        "features": [
            {"attributes": {"OBJECTID": 224, "STATE_NAME": "California", "POP2000": 419880}},
            {"attributes": {"OBJECTID": 225, "STATE_NAME": "California", "POP2000": 1443741}},
            {"attributes": {"OBJECTID": 226, "STATE_NAME": "California", "POP2000": 246646}},
        ],
        "exceededTransferLimit": False,
    },
    "spatial": {
        "objectIdFieldName": "OBJECTID",
        "features": [
            {"attributes": {"STATE_NAME": "California", "POP2000": 419880}},
            {"attributes": {"STATE_NAME": "Oregon",     "POP2000": 62779}},
            {"attributes": {"STATE_NAME": "Washington", "POP2000": 55180}},
        ],
        "exceededTransferLimit": False,
    },
    "geojson": {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": 870,
                "geometry": {
                    "type": "MultiPolygon",
                    "coordinates": [
                        [[[-120.005, 39.067], [-119.994, 39.067],
                          [-119.994, 38.999], [-120.005, 38.999],
                          [-120.005, 39.067]]]
                    ],
                },
                "properties": {"STATE_NAME": "Nevada"},
            }
        ],
    },
}


# ---------------------------------------------------------------------------
# Core request helper
# ---------------------------------------------------------------------------

def query_feature_layer(params: dict, mock_key: str | None = None) -> dict:
    params.setdefault("f", "json")
    url = BASE_URL + "?" + urllib.parse.urlencode(params)
    print(f"  GET {url}")

    if MOCK and mock_key:
        print("  (mock response)")
        return MOCK_RESPONSES[mock_key]

    with urllib.request.urlopen(url, timeout=15) as resp:
        return json.loads(resp.read())


# ---------------------------------------------------------------------------
# Individual tests
# ---------------------------------------------------------------------------

def test_count_only():
    """Return just the feature count (no geometry, no attributes)."""
    result = query_feature_layer(
        {"where": "1=1", "returnCountOnly": "true"},
        mock_key="count",
    )
    print(f"  -> count: {result.get('count')}\n")


def test_basic_query():
    """Fetch first 5 features with all fields, no geometry."""
    result = query_feature_layer(
        {
            "where": "1=1",
            "outFields": "*",
            "returnGeometry": "false",
            "resultRecordCount": 5,
            "resultOffset": 0,
            "orderByFields": "OBJECTID ASC",
        },
        mock_key="basic",
    )
    features = result.get("features", [])
    print(f"  -> features returned: {len(features)}")
    for feat in features:
        print(f"     {feat['attributes']}")
    exceeded = result.get("exceededTransferLimit", False)
    if exceeded:
        print("  (more records available — use resultOffset to paginate)")
    print()


def test_attribute_filter():
    """Filter by a WHERE clause on an attribute."""
    result = query_feature_layer(
        {
            "where": "STATE_NAME = 'California'",
            "outFields": "OBJECTID,STATE_NAME,POP2000",
            "returnGeometry": "false",
        },
        mock_key="california",
    )
    features = result.get("features", [])
    print(f"  -> features in California: {len(features)}")
    for feat in features[:3]:
        print(f"     {feat['attributes']}")
    print()


def test_spatial_query():
    """Filter by a bounding box envelope (WGS84)."""
    envelope = {
        "xmin": -125.0,
        "ymin": 32.0,
        "xmax": -115.0,
        "ymax": 42.0,
        "spatialReference": {"wkid": 4326},
    }
    result = query_feature_layer(
        {
            "where": "1=1",
            "geometry": json.dumps(envelope),
            "geometryType": "esriGeometryEnvelope",
            "inSR": "4326",
            "spatialRel": "esriSpatialRelIntersects",
            "outFields": "STATE_NAME,POP2000",
            "returnGeometry": "false",
        },
        mock_key="spatial",
    )
    features = result.get("features", [])
    print(f"  -> features intersecting Pacific coast bbox: {len(features)}")
    for feat in features:
        print(f"     {feat['attributes']}")
    print()


def test_geojson_output():
    """Request GeoJSON format instead of ESRI JSON."""
    result = query_feature_layer(
        {
            "where": "STATE_NAME = 'Nevada'",
            "outFields": "STATE_NAME",
            "returnGeometry": "true",
            "f": "geojson",
        },
        mock_key="geojson",
    )
    features = result.get("features", [])
    if features:
        feat = features[0]
        geom = feat.get("geometry", {})
        print(f"  -> type: {feat.get('type')}")
        print(f"     properties: {feat.get('properties')}")
        print(f"     geometry type: {geom.get('type')}")
        print(f"     coordinate rings: {len(geom.get('coordinates', []))}")
    print()


# ---------------------------------------------------------------------------
# Entry point
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    mode = "MOCK" if MOCK else f"LIVE → {BASE_URL}"
    print(f"ArcGIS REST API — Feature Layer Query Tests [{mode}]")
    print("=" * 60)

    print("[1] Count only (returnCountOnly=true)")
    test_count_only()

    print("[2] Basic query — first 5 features, no geometry")
    test_basic_query()

    print("[3] Attribute filter — WHERE STATE_NAME = 'California'")
    test_attribute_filter()

    print("[4] Spatial query — bounding box over Pacific coast")
    test_spatial_query()

    print("[5] GeoJSON output — f=geojson")
    test_geojson_output()

    print("All tests complete.")
    if MOCK:
        print("\nTo run against the real ArcGIS endpoint:")
        print("  ARCGIS_MOCK=false python arcgis_query_test.py")
