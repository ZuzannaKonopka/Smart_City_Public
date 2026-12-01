import json
import os

import folium
import pandas as pd
import psycopg2
import streamlit as st
from folium.plugins import Fullscreen, MousePosition
from neo4j import GraphDatabase
from streamlit_folium import st_folium

st.set_page_config(
    page_title="Smart City AGH | Trasy piesze",
    page_icon="🗺️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ---------------------------------------------------------------------
# Konfiguracja
# ---------------------------------------------------------------------
PG = {
    "host": os.getenv("PG_HOST", "localhost"),
    "port": int(os.getenv("PG_PORT", "5433")),
    "dbname": os.getenv("PG_DATABASE", "osm"),
    "user": os.getenv("PG_USER", "postgres"),
    "password": os.getenv("PG_PASSWORD", "postgres"),
}
MG_URI = os.getenv("MEMGRAPH_URI", "bolt://localhost:7687")
MG_USER = os.getenv("MEMGRAPH_USER", "")
MG_PASSWORD = os.getenv("MEMGRAPH_PASSWORD", "")
MAX_SNAP_M = float(os.getenv("MAX_SNAP_DISTANCE_M", "50"))

STATUS = {
    "lit_yes_osm": {
        "label": "Oświetlone wg OSM (lit=yes)",
        "short": "Oświetlone (OSM)",
        "color": "#16a36a",
    },
    "gesut_nearby": {
        "label": "Punkt GESUT w pobliżu",
        "short": "W pobliżu GESUT",
        "color": "#159bb5",
    },
    "unknown": {
        "label": "Niezweryfikowane (brak atrybutu)",
        "short": "Niezweryfikowane",
        "color": "#8793a3",
    },
    "lit_no_osm": {
        "label": "Nieoświetlone wg OSM (lit=no)",
        "short": "Nieoświetlone (OSM)",
        "color": "#ef9090",
    },
    "conflict_osm_no_gesut": {
        "label": "Rozbieżność (OSM vs GESUT)",
        "short": "Rozbieżność źródeł",
        "color": "#e99a32",
    },
}

WEIGHTS = {
    "Najkrótsza trasa": "length_m",
    "Uwzględnienie informacji o oświetleniu": "routing_cost",
    "Wariant testowy – większa kara": "routing_cost_test",
}

# Różne grubości i wzory linii sprawiają, że nakładające się trasy pozostają czytelne.
ROUTE_STYLES = {
    "Najkrótsza trasa": {
        "color": "#d946ef",
        "weight": 8,
        "casing_weight": 12,
        "dash_array": None,
        "short": "Trasa: Najkrótsza",
    },
    "Uwzględnienie informacji o oświetleniu": {
        "color": "#00d4ff",
        "weight": 5,
        "casing_weight": 9,
        "dash_array": None,
        "short": "Trasa: Oświetlona",
    },
    "Wariant testowy – większa kara": {
        "color": "#ff3b30",
        "weight": 4,
        "casing_weight": 8,
        "dash_array": "10, 8",
        "short": "Trasa: Większa kara",
    },
}

# ---------------------------------------------------------------------
# Styl interfejsu
# ---------------------------------------------------------------------
st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@600;700;800&display=swap');
      html, body, [class*="css"] { font-family: 'DM Sans', sans-serif; }
      .stApp { background: #f5f7fb; }
      [data-testid="stHeader"] { background: rgba(245,247,251,.92); }
      [data-testid="stSidebar"] { background: #111827; }
      [data-testid="stSidebar"] * { color: #eef2f7 !important; }
      [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p { color: #cbd5e1 !important; }
      [data-testid="stSidebar"] [data-baseweb="radio"] label { color: #eef2f7 !important; }
      [data-testid="stSidebar"] .stCheckbox label { color: #eef2f7 !important; }
      .block-container { padding-top: 1.35rem; padding-bottom: 2rem; max-width: 1600px; }
      .hero {
        background: linear-gradient(115deg,#101d35 0%,#173b58 55%,#176b73 100%);
        border-radius: 20px; padding: 25px 30px; color: white;
        box-shadow: 0 12px 30px rgba(17,35,60,.13); margin-bottom: 18px;
      }
      .hero-kicker { color: #9edbd6; text-transform: uppercase; letter-spacing: .13em;
        font-size: 11px; font-weight: 700; margin-bottom: 7px; }
      .hero h1 { font-family: 'Manrope',sans-serif; font-size: 27px; line-height: 1.2;
        font-weight: 800; margin: 0 0 8px 0; color: white; }
      .hero p { color: #d7e5ef; margin: 0; font-size: 14px; }
      .section-title { font-family: 'Manrope',sans-serif; color: #17243a;
        font-size: 17px; font-weight: 800; margin: 4px 0 10px 0; }
      .metric-card {
        background: white; border: 1px solid #e6ebf2; border-radius: 14px;
        padding: 13px 16px; min-height: 82px; box-shadow: 0 3px 12px rgba(20,40,70,.035);
      }
      .metric-label { color: #64748b; font-size: 11px; font-weight: 700;
        text-transform: uppercase; letter-spacing: .06em; }
      .metric-value { color: #17243a; font-family: 'Manrope',sans-serif;
        font-size: 22px; font-weight: 800; margin-top: 4px; }
      .hint {
        background: #edf5f8; border-left: 3px solid #159bb5; border-radius: 8px;
        padding: 10px 12px; color: #365266; font-size: 12px; margin: 8px 0 12px 0;
      }
      .legend-row {
        display: flex; align-items: center; justify-content: space-between;
        gap: 8px; margin: 6px 0; font-size: 12px;
      }
      .legend-left { display: flex; align-items: center; gap: 8px; }
      .legend-dot {
        width: 10px; height: 10px; border-radius: 50%;
        display: inline-block; flex-shrink: 0;
      }
      .legend-line {
        width: 18px; height: 0; display: inline-block; flex-shrink: 0;
      }
      .legend-count {
        color: #94a3b8 !important; font-variant-numeric: tabular-nums; font-size: 11px;
      }
      div[data-testid="stButton"] button[kind="primary"] {
        background: #137b80; border: 0; border-radius: 10px; font-weight: 700;
      }
      div[data-testid="stButton"] button { border-radius: 10px; }
      div[data-testid="stDataFrame"] { background: white; border-radius: 12px; }
      .small-note { color:#64748b; font-size:11px; }
      footer { visibility: hidden; }
    </style>
    """,
    unsafe_allow_html=True,
)


def pg_connect():
    return psycopg2.connect(**PG)


def fmt_int(value):
    return f"{int(value):,}".replace(",", " ")


@st.cache_data(ttl=300, show_spinner="Odczyt zasięgu danych z PostGIS...")
def load_extent():
    """Wyznacza zasięg sieci faktycznie zapisanej w widoku M3."""
    sql = """
    SELECT
      MIN(LEAST(source_lon, target_lon)),
      MIN(LEAST(source_lat, target_lat)),
      MAX(GREATEST(source_lon, target_lon)),
      MAX(GREATEST(source_lat, target_lat)),
      COUNT(*)
    FROM v_m3_segments
    """
    with pg_connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            row = cur.fetchone()
    if not row or row[4] == 0:
        raise RuntimeError("Widok v_m3_segments nie zawiera odcinków.")
    west, south, east, north, count = row
    dx = max((east - west) * 0.04, 0.00035)
    dy = max((north - south) * 0.04, 0.00025)
    return {
        "bounds": [[south - dy, west - dx], [north + dy, east + dx]],
        "center": [(south + north) / 2, (west + east) / 2],
        "count": int(count),
        "raw_bounds": [[south, west], [north, east]],
    }


@st.cache_data(ttl=300)
def load_status_counts():
    """Zwraca liczbę odcinków dla każdego statusu oświetlenia."""
    sql = "SELECT lit_status, COUNT(*) FROM v_m3_segments GROUP BY lit_status"
    with pg_connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            return {row[0]: int(row[1]) for row in cur.fetchall()}


def load_node_coords(osm_ids):
    """Fallback współrzędnych z PostGIS, jeśli węzły w Memgraph nie mają lat/lon."""
    if not osm_ids:
        return {}
    sql = """
    WITH graph_nodes AS (
      SELECT source_id AS osm_id, source_lat AS lat, source_lon AS lon
      FROM v_m3_segments
      WHERE source_id = ANY(%s)
      UNION
      SELECT target_id AS osm_id, target_lat AS lat, target_lon AS lon
      FROM v_m3_segments
      WHERE target_id = ANY(%s)
    )
    SELECT DISTINCT ON (osm_id) osm_id, lat, lon
    FROM graph_nodes
    """
    ids = [int(i) for i in osm_ids]
    with pg_connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (ids, ids))
            return {int(r[0]): (float(r[1]), float(r[2])) for r in cur.fetchall()}


def snap_to_node(lon, lat):
    """Dopasowuje kliknięcie do najbliższego węzła istniejącego grafu."""
    sql = """
    WITH graph_nodes AS (
      SELECT source_id AS osm_id, source_lon AS lon, source_lat AS lat
      FROM v_m3_segments
      UNION
      SELECT target_id, target_lon, target_lat
      FROM v_m3_segments
    ), clicked AS (
      SELECT ST_Transform(ST_SetSRID(ST_MakePoint(%s,%s),4326),2180) AS geom
    ), candidates AS (
      SELECT osm_id, lon, lat,
        ST_Transform(ST_SetSRID(ST_MakePoint(lon,lat),4326),2180) AS geom
      FROM graph_nodes
    )
    SELECT c.osm_id, c.lon, c.lat, ST_Distance(c.geom,p.geom)
    FROM candidates c CROSS JOIN clicked p
    ORDER BY c.geom <-> p.geom
    LIMIT 1
    """
    with pg_connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql, (lon, lat))
            row = cur.fetchone()
    if row is None:
        return None
    return {
        "osm_id": int(row[0]), "lon": float(row[1]), "lat": float(row[2]),
        "distance_m": float(row[3]), "clicked_lon": lon, "clicked_lat": lat,
    }


@st.cache_data(ttl=300, show_spinner="Wczytywanie sieci pieszej z PostGIS...")
def load_network():
    sql = """
    SELECT way_id, sequence_id, edge_key, lit_status,
      ST_AsGeoJSON(ST_SetSRID(ST_MakeLine(
        ST_MakePoint(source_lon,source_lat),
        ST_MakePoint(target_lon,target_lat)),4326))
    FROM v_m3_segments
    ORDER BY way_id, sequence_id
    """
    features = []
    with pg_connect() as conn:
        with conn.cursor() as cur:
            cur.execute(sql)
            for way_id, seq, key, status, geom in cur.fetchall():
                features.append({
                    "type": "Feature",
                    "geometry": json.loads(geom),
                    "properties": {
                        "way_id": way_id,
                        "sequence_id": seq,
                        "edge_key": key,
                        "lit_status": status,
                        "status_label": STATUS.get(status, {}).get("short", status),
                    },
                })
    return features


def calculate_route(start_id, end_id, weight):
    if weight not in WEIGHTS.values():
        raise ValueError("Nieobsługiwane kryterium kosztu.")
    query = f"""
    MATCH (s:OSMNode {{osm_id:$start_id}}),
          (t:OSMNode {{osm_id:$end_id}})
    MATCH p = (s)-[:SEGMENT *WSHORTEST (r, n | r.{weight}) total_cost]-(t)
    RETURN total_cost AS cost, p AS path
    """
    auth = (MG_USER, MG_PASSWORD) if MG_USER else None
    with GraphDatabase.driver(MG_URI, auth=auth) as driver:
        driver.verify_connectivity()
        with driver.session() as session:
            record = session.run(
                query, start_id=start_id, end_id=end_id
            ).single()
    if record is None:
        return None

    path = record["path"]
    nodes = []
    for node in path.nodes:
        props = dict(node)
        nodes.append({
            "osm_id": props.get("osm_id"),
            "lon": float(props["lon"]) if props.get("lon") is not None else None,
            "lat": float(props["lat"]) if props.get("lat") is not None else None,
        })

    missing_ids = [
        int(n["osm_id"])
        for n in nodes
        if n.get("osm_id") is not None and (n.get("lat") is None or n.get("lon") is None)
    ]
    if missing_ids:
        fallback = load_node_coords(missing_ids)
        for n in nodes:
            if n.get("osm_id") is not None and (n.get("lat") is None or n.get("lon") is None):
                pos = fallback.get(int(n["osm_id"]))
                if pos:
                    n["lat"], n["lon"] = pos

    edges = [dict(rel) for rel in path.relationships]
    return {
        "nodes": nodes,
        "edges": edges,
        "length_m": sum(float(e.get("length_m", 0.0)) for e in edges),
        "cost": float(record["cost"]),
        "segments": len(edges),
    }


def route_status_counts(route):
    counts = {key: 0 for key in STATUS}
    for edge in route["edges"]:
        counts[edge["lit_status"]] = counts.get(edge["lit_status"], 0) + 1
    return counts


def make_route_table(routes):
    rows = []
    for label, route in routes.items():
        counts = route_status_counts(route)
        row = {
            "Wariant trasy": label,
            "Długość [m]": round(route["length_m"], 1),
            "Odcinki": route["segments"],
        }
        for status_key, meta in STATUS.items():
            row[meta["short"]] = counts[status_key]
        row["Koszt optymalizacji"] = round(route["cost"], 2)
        rows.append(row)
    return pd.DataFrame(rows)


def add_network_layers(m, features, dimmed=False):
    line_weight = 1.6 if dimmed else 2.4
    line_opacity = 0.28 if dimmed else 0.82
    for status_key, meta in STATUS.items():
        subset = [
            feature for feature in features
            if feature["properties"]["lit_status"] == status_key
        ]
        if not subset:
            continue
        group = folium.FeatureGroup(
            name=f'{meta["short"]} ({fmt_int(len(subset))})',
            show=(status_key in ("lit_yes_osm", "gesut_nearby", "unknown")),
        )
        folium.GeoJson(
            {"type": "FeatureCollection", "features": subset},
            style_function=lambda feature, color=meta["color"]: {
                "color": color,
                "weight": line_weight,
                "opacity": line_opacity,
            },
            highlight_function=lambda feature: {
                "weight": 4.2,
                "opacity": 1.0,
            },
            tooltip=folium.GeoJsonTooltip(
                fields=["edge_key", "status_label"],
                aliases=["Id odcinka:", "Status:"],
                sticky=False,
            ),
        ).add_to(group)
        group.add_to(m)


def add_route_layers(m, routes):
    """Rysuje wyznaczone trasy jako wyraźne warstwy na osobnym panelu nad siecią."""
    folium.map.CustomPane("routes_pane", z_index=450).add_to(m)
    all_coords = []
    for label, route in routes.items():
        coords = [
            [float(n["lat"]), float(n["lon"])]
            for n in route["nodes"]
            if n.get("lat") is not None and n.get("lon") is not None
        ]
        if len(coords) < 2:
            continue
        all_coords.extend(coords)
        style = ROUTE_STYLES[label]
        group = folium.FeatureGroup(
            name=f'{style["short"]} ({route["length_m"]:.0f} m)',
            show=True,
        )
        folium.PolyLine(
            coords,
            color="#0f172a",
            weight=style["casing_weight"],
            opacity=0.85,
            line_cap="round",
            line_join="round",
            pane="routes_pane",
        ).add_to(group)
        folium.PolyLine(
            coords,
            color=style["color"],
            weight=style["weight"],
            opacity=1.0,
            dash_array=style["dash_array"],
            line_cap="round",
            line_join="round",
            pane="routes_pane",
            tooltip=f'{label}: {route["length_m"]:.1f} m ({route["segments"]} odc.)',
        ).add_to(group)
        group.add_to(m)
    return all_coords


# ---------------------------------------------------------------------
# Stan aplikacji
# ---------------------------------------------------------------------
for key, default in {
    "point_a": None,
    "point_b": None,
    "routes": None,
    "last_click": None,
    "map_version": 0,
}.items():
    if key not in st.session_state:
        st.session_state[key] = default

# ---------------------------------------------------------------------
# Nagłówek
# ---------------------------------------------------------------------
st.markdown(
    """
    <div class="hero">
      <div class="hero-kicker">Smart City · AGH Kraków</div>
      <h1>Inteligentne wyznaczanie tras pieszych</h1>
      <p>Analiza informacji o oświetleniu i porównanie wariantów tras
      na sieci drogowej Miasteczka Studenckiego AGH.</p>
    </div>
    """,
    unsafe_allow_html=True,
)

try:
    extent = load_extent()
    status_counts = load_status_counts()
except Exception as exc:
    st.error("Nie udało się odczytać zasięgu sieci z PostGIS. Sprawdź widok v_m3_segments.")
    st.exception(exc)
    st.stop()

# Górne wskaźniki
a, b, c, d = st.columns(4)
for col, label, value in [
    (a, "Odcinki sieci", fmt_int(extent["count"])),
    (b, "Maks. snapowanie", f"{MAX_SNAP_M:.0f} m"),
    (c, "Baza przestrzenna", "PostGIS"),
    (d, "Silnik tras", "Memgraph"),
]:
    col.markdown(
        f'<div class="metric-card"><div class="metric-label">{label}</div>'
        f'<div class="metric-value">{value}</div></div>',
        unsafe_allow_html=True,
    )

# ---------------------------------------------------------------------
# Panel boczny
# ---------------------------------------------------------------------
with st.sidebar:
    st.markdown("## SMART CITY")
    st.caption("Panel sterowania analizą tras")
    st.divider()
    st.markdown("### 1. Wybór punktów")
    mode = st.radio(
        "Kliknięcie na mapie ustawi:",
        ["Punkt A · początek", "Punkt B · koniec"],
        index=0,
    )
    st.markdown("### 2. Warstwy mapy")
    show_network = st.checkbox("Sieć piesza i statusy", value=True)
    st.caption("Poszczególne statusy, trasy i podkład przełączysz ikoną warstw w prawym górnym rogu mapy.")
    st.markdown("### 3. Parametry")
    st.caption(f"Maksymalna odległość dopasowania punktu: **{MAX_SNAP_M:.0f} m**")
    st.caption("Punkty są dopasowywane do najbliższego istniejącego węzła grafu.")
    st.divider()
    st.markdown("### Legenda statusów")
    for status_key, meta in STATUS.items():
        cnt = status_counts.get(status_key, 0)
        st.markdown(
            f'<div class="legend-row">'
            f'<span class="legend-left"><span class="legend-dot" '
            f'style="background:{meta["color"]}"></span>{meta["short"]}</span>'
            f'<span class="legend-count">{fmt_int(cnt)}</span></div>',
            unsafe_allow_html=True,
        )
    if st.session_state.routes:
        st.divider()
        st.markdown("### Legenda tras")
        for label, style in ROUTE_STYLES.items():
            if label in st.session_state.routes:
                border_style = "dashed" if style["dash_array"] else "solid"
                st.markdown(
                    f'<div class="legend-row">'
                    f'<span class="legend-left"><span class="legend-line" '
                    f'style="border-top:3px {border_style} {style["color"]};"></span>'
                    f'{label}</span></div>',
                    unsafe_allow_html=True,
                )
    st.divider()
    st.caption("Dane: OpenStreetMap oraz punkty GESUT zdigitalizowane na potrzeby projektu.")

# ---------------------------------------------------------------------
# Punkty i mapa
# ---------------------------------------------------------------------
left, right = st.columns([3.15, 1], gap="large")

with right:
    st.markdown('<div class="section-title">Punkty trasy</div>', unsafe_allow_html=True)
    for key, label, color in (
        ("point_a", "Punkt A · start", "#16a36a"),
        ("point_b", "Punkt B · meta", "#2563eb"),
    ):
        point = st.session_state[key]
        if point:
            st.markdown(
                f'<div class="metric-card"><div class="metric-label">{label}</div>'
                f'<div class="metric-value" style="font-size:17px;color:{color}">'
                f'OSM {point["osm_id"]}</div>'
                f'<div class="small-note">Dopasowanie: {point["distance_m"]:.1f} m</div></div>',
                unsafe_allow_html=True,
            )
        else:
            st.info(f"{label}: nie wybrano")

    ready = st.session_state.point_a is not None and st.session_state.point_b is not None
    run_routes = st.button(
        "Wyznacz i porównaj trasy",
        type="primary",
        disabled=not ready,
        use_container_width=True,
    )
    if st.button("Wyczyść punkty i trasy", use_container_width=True):
        st.session_state.point_a = None
        st.session_state.point_b = None
        st.session_state.routes = None
        st.session_state.last_click = None
        st.session_state.map_version += 1
        st.rerun()

    st.markdown(
        '<div class="hint">Wybierz tryb A lub B, a następnie kliknij odpowiednie '
        'miejsce na mapie. Po wyborze obu punktów kliknij „Wyznacz i porównaj trasy”.</div>',
        unsafe_allow_html=True,
    )

with left:
    st.markdown('<div class="section-title">Mapa obszaru badawczego · Miasteczko Studenckie AGH</div>', unsafe_allow_html=True)
    try:
        m = folium.Map(
            location=extent["center"],
            zoom_start=16,
            tiles=None,
            control_scale=True,
            prefer_canvas=True,
        )

        # Kompaktowy wygląd rozwijanej kontrolki warstw.
        m.get_root().header.add_child(
            folium.Element(
                """
                <style>
                  .leaflet-control-layers {
                    font-family: 'DM Sans', system-ui, sans-serif !important;
                    font-size: 12px !important;
                    border-radius: 10px !important;
                    box-shadow: 0 4px 14px rgba(15, 23, 42, 0.16) !important;
                    border: 1px solid rgba(15, 23, 42, 0.12) !important;
                  }
                  .leaflet-control-layers-expanded {
                    padding: 8px 12px !important;
                    max-width: 245px;
                    max-height: 360px;
                    overflow-y: auto;
                    background: rgba(255, 255, 255, 0.95) !important;
                  }
                  .leaflet-control-layers label {
                    margin-bottom: 3px !important;
                    line-height: 1.35 !important;
                  }
                </style>
                """
            )
        )

        # Podkłady mapowe.
        folium.TileLayer(
            tiles="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png",
            name="OpenStreetMap",
            attr='© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors',
            overlay=False,
            control=True,
            show=True,
            max_zoom=19,
        ).add_to(m)
        folium.TileLayer(
            tiles="https://{s}.basemaps.cartocdn.com/light_all/{z}/{x}/{y}{r}.png",
            name="CartoDB · jasny",
            attr="© OpenStreetMap contributors © CARTO",
            overlay=False,
            control=True,
            show=False,
            max_zoom=20,
        ).add_to(m)
        folium.TileLayer(
            tiles="https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer/tile/{z}/{y}/{x}",
            name="Zdjęcia satelitarne",
            attr="Tiles © Esri",
            overlay=False,
            control=True,
            show=False,
            max_zoom=19,
        ).add_to(m)

        # Ramka rzeczywistego zasięgu danych sieciowych.
        folium.Rectangle(
            bounds=extent["raw_bounds"],
            color="#0f6470",
            weight=2,
            opacity=0.85,
            fill=False,
            dash_array="7, 6",
            tooltip="Zasięg sieci w bazie PostGIS",
        ).add_to(m)

        has_routes = bool(st.session_state.routes)

        if show_network:
            network = load_network()
            add_network_layers(m, network, dimmed=has_routes)

        route_coords = []
        if has_routes:
            route_coords = add_route_layers(m, st.session_state.routes)

        # Zaznaczenie kliknięcia oraz punktu grafowego po snapowaniu (zawsze na wierzchu).
        for key, label, color in (
            ("point_a", "A", "#16a36a"),
            ("point_b", "B", "#2563eb"),
        ):
            point = st.session_state[key]
            if point:
                folium.PolyLine(
                    [[point["clicked_lat"], point["clicked_lon"]],
                     [point["lat"], point["lon"]]],
                    color=color, weight=2, dash_array="4, 5", opacity=0.9,
                ).add_to(m)
                folium.CircleMarker(
                    [point["lat"], point["lon"]],
                    radius=6, color="#0f172a", weight=2,
                    fill=True, fill_color=color, fill_opacity=1,
                    tooltip=f"Punkt {label} · węzeł grafu OSM {point['osm_id']}",
                ).add_to(m)
                folium.CircleMarker(
                    [point["clicked_lat"], point["clicked_lon"]],
                    radius=8, color="white", weight=3,
                    fill=True, fill_color=color, fill_opacity=1,
                    tooltip=f"Punkt {label} · miejsce kliknięcia",
                ).add_to(m)

        # Zwijana kontrolka warstw – nie zasłania mapy.
        folium.LayerControl(collapsed=True, position="topright").add_to(m)
        Fullscreen(position="topleft").add_to(m)
        MousePosition(
            position="bottomleft",
            separator=" | ",
            prefix="WGS84",
            num_digits=5,
        ).add_to(m)

        # Jeśli wyznaczono trasy, przybliż widok do trasy i punktów A/B.
        if route_coords:
            for key in ("point_a", "point_b"):
                pt = st.session_state[key]
                if pt:
                    route_coords.append([pt["lat"], pt["lon"]])
                    route_coords.append([pt["clicked_lat"], pt["clicked_lon"]])
            lats = [c[0] for c in route_coords]
            lons = [c[1] for c in route_coords]
            m.fit_bounds(
                [[min(lats), min(lons)], [max(lats), max(lons)]],
                padding=(45, 45),
            )
        else:
            m.fit_bounds(extent["bounds"])

        map_result = st_folium(
            m,
            height=690,
            use_container_width=True,
            returned_objects=["last_clicked"],
            key=f"smart_city_map_{st.session_state.map_version}",
        )
    except Exception as exc:
        st.error("Nie udało się przygotować mapy lub pobrać danych z PostGIS.")
        st.exception(exc)
        st.stop()

    click = map_result.get("last_clicked") if map_result else None
    if click:
        click_id = (round(click["lat"], 7), round(click["lng"], 7))
        if click_id != st.session_state.last_click:
            st.session_state.last_click = click_id
            try:
                point = snap_to_node(click["lng"], click["lat"])
                if point is None:
                    st.error("Nie znaleziono węzłów grafu w PostGIS.")
                elif point["distance_m"] > MAX_SNAP_M:
                    st.warning(
                        f'Najbliższy węzeł grafu jest oddalony o {point["distance_m"]:.1f} m. '
                        f'Limit wynosi {MAX_SNAP_M:.0f} m. Wybierz punkt bliżej sieci.'
                    )
                else:
                    target = "point_a" if mode.startswith("Punkt A") else "point_b"
                    st.session_state[target] = point
                    st.session_state.routes = None
                    st.rerun()
            except Exception as exc:
                st.error("Błąd dopasowania punktu w PostGIS.")
                st.exception(exc)

# ---------------------------------------------------------------------
# Obliczanie tras
# ---------------------------------------------------------------------
if run_routes:
    point_a = st.session_state.point_a
    point_b = st.session_state.point_b
    if point_a["osm_id"] == point_b["osm_id"]:
        st.warning("Punkty A i B zostały dopasowane do tego samego węzła grafu.")
    else:
        results, errors = {}, []
        progress = st.progress(0, text="Obliczanie trzech niezależnych wariantów w Memgraph...")
        for index, (label, weight) in enumerate(WEIGHTS.items(), start=1):
            try:
                route = calculate_route(point_a["osm_id"], point_b["osm_id"], weight)
                if route is None:
                    errors.append(f"{label}: brak ścieżki między punktami.")
                else:
                    results[label] = route
            except Exception as exc:
                errors.append(f"{label}: {exc}")
            progress.progress(index / len(WEIGHTS))
        progress.empty()
        st.session_state.routes = results
        for error in errors:
            st.warning(error)
        if results:
            st.session_state.map_version += 1
            st.rerun()
        else:
            st.error(
                "Nie znaleziono tras. Sprawdź, czy graf został zaimportowany "
                "i czy istnieje właściwość routing_cost_test."
            )

# ---------------------------------------------------------------------
# Wyniki
# ---------------------------------------------------------------------
if st.session_state.routes:
    st.divider()
    st.markdown('<div class="section-title">Porównanie wyznaczonych tras</div>', unsafe_allow_html=True)
    routes = st.session_state.routes
    shortest = routes.get("Najkrótsza trasa")
    cols = st.columns(3)
    for col, label in zip(cols, WEIGHTS.keys()):
        route = routes.get(label)
        if route:
            color = ROUTE_STYLES[label]["color"]
            col.markdown(
                f'<div class="metric-card" style="border-top:3px solid {color};">'
                f'<div class="metric-label">{label}</div>'
                f'<div class="metric-value">{route["length_m"]:.1f} m</div>'
                f'<div class="small-note">{route["segments"]} odcinków · koszt {route["cost"]:.1f}</div></div>',
                unsafe_allow_html=True,
            )

    if shortest:
        for label, route in routes.items():
            if label != "Najkrótsza trasa":
                delta = route["length_m"] - shortest["length_m"]
                pct = (delta / shortest["length_m"] * 100) if shortest["length_m"] else 0
                st.caption(f"{label}: różnica względem najkrótszej trasy {delta:+.1f} m ({pct:+.1f}%).")

    st.dataframe(
        make_route_table(routes),
        use_container_width=True,
        hide_index=True,
    )

    chart_col, detail_col = st.columns([1, 1], gap="large")
    with chart_col:
        st.markdown("**Struktura statusów na trasach**")
        chart_rows = []
        for label, route in routes.items():
            counts = route_status_counts(route)
            for status_key, count in counts.items():
                chart_rows.append({
                    "Wariant": label,
                    "Status": STATUS[status_key]["short"],
                    "Liczba odcinków": count,
                })
        if chart_rows:
            chart_df = pd.DataFrame(chart_rows)
            pivot = chart_df.pivot(
                index="Wariant", columns="Status", values="Liczba odcinków"
            ).fillna(0)
            st.bar_chart(pivot)

    with detail_col:
        st.markdown("**Szczegóły wariantów**")
        for label, route in routes.items():
            with st.expander(label, expanded=(label == "Najkrótsza trasa")):
                counts = route_status_counts(route)
                st.write(f'Łączna długość: **{route["length_m"]:.1f} m**')
                st.write(f'Liczba odcinków: **{route["segments"]}**')
                st.write(f'Koszt optymalizacji: **{route["cost"]:.2f}**')
                for status_key, count in counts.items():
                    st.caption(f'{STATUS[status_key]["short"]}: {count}')

    st.download_button(
        "Pobierz porównanie tras (CSV)",
        make_route_table(routes).to_csv(index=False).encode("utf-8-sig"),
        file_name="smart_city_porownanie_tras.csv",
        mime="text/csv",
    )

st.divider()
st.markdown(
    """
    <div class="small-note">
      Źródła i ograniczenia: podkłady mapowe pochodzą z OpenStreetMap, CartoDB i Esri.
      Dane sieciowe oraz statusy pochodzą z lokalnej bazy PostGIS. Kliknięcie jest
      dopasowywane do najbliższego istniejącego węzła grafu, a nie do dowolnego punktu
      na odcinku. „W pobliżu GESUT” oznacza bliskość zdigitalizowanego punktu infrastruktury,
      a nie formalne potwierdzenie działania oświetlenia. Status „Niezweryfikowane” oznacza
      brak atrybutu oświetlenia w źródłach OSM i GESUT. Wynik nie stanowi certyfikowanej oceny bezpieczeństwa.
    </div>
    """,
    unsafe_allow_html=True,
)