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
        "label": "Oświetlenie oznaczone w OSM",
        "short": "OSM: lit=yes",
        "color": "#16a36a",
    },
    "gesut_nearby": {
        "label": "Punkt GESUT w pobliżu",
        "short": "GESUT blisko",
        "color": "#159bb5",
    },
    "unknown": {
        "label": "Brak informacji",
        "short": "Brak potwierdzenia w danych OSM i GESUT",
        "color": "#8793a3",
    },
    "lit_no_osm": {
        "label": "OSM: lit=no",
        "short": "Brak oświetlenia według OSM",
        "color": "#ef9090",
    },
    "conflict_osm_no_gesut": {
        "label": "OSM: lit=no, punkt GESUT w pobliżu",
        "short": "Rozbieżność: OSM i GESUT",
        "color": "#e99a32",
    },
}
WEIGHTS = {
    "Najkrótsza trasa": "length_m",
    "Uwzględnienie informacji o oświetleniu": "routing_cost",
    "Wariant testowy – większa kara": "routing_cost_test",
}
ROUTE_COLORS = {
    "Najkrótsza trasa": "#EA02FF",
    "Uwzględnienie informacji o oświetleniu": "#05ff9b",
    "Wariant testowy – większa kara": "#ff0000",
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
      .legend-row { display:flex; align-items:center; gap:8px; margin:5px 0;
        color:#475569; font-size:12px; }
      .legend-dot { width:10px; height:10px; border-radius:50%; display:inline-block; }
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
    # Margines ok. 4% zapewnia miejsce na obramowanie obszaru.
    dx = max((east - west) * 0.04, 0.00035)
    dy = max((north - south) * 0.04, 0.00025)
    return {
        "bounds": [[south - dy, west - dx], [north + dy, east + dx]],
        "center": [(south + north) / 2, (west + east) / 2],
        "count": int(count),
        "raw_bounds": [[south, west], [north, east]],
    }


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
                        "way_id": way_id, "sequence_id": seq,
                        "edge_key": key, "lit_status": status,
                    },
                })
    return features


def calculate_route(start_id, end_id, weight):
    if weight not in WEIGHTS.values():
        raise ValueError("Nieobsługiwane kryterium kosztu.")
    query = f"""
    MATCH (s:OSMNode {{osm_id:$start_id}}),
          (t:OSMNode {{osm_id:$end_id}})
    MATCH p = (s)-[rs:SEGMENT *WSHORTEST (r, n | r.{weight}) total_cost]-(t)
    RETURN
      total_cost AS cost,
      [n IN nodes(p) | {{osm_id:n.osm_id, lon:n.lon, lat:n.lat}}] AS route_nodes,
      [r IN rs | {{length_m:r.length_m, lit_status:r.lit_status}}] AS route_edges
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
    nodes = [dict(n) for n in record["route_nodes"]]
    edges = [dict(e) for e in record["route_edges"]]
    return {
        "nodes": nodes,
        "edges": edges,
        "length_m": sum(float(e["length_m"]) for e in edges),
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
        rows.append({
            "Wariant trasy": label,
            "Długość [m]": round(route["length_m"], 1),
            "Odcinki": route["segments"],
            "OSM lit=yes": counts["lit_yes_osm"],
            "GESUT blisko": counts["gesut_nearby"],
            "Brak danych": counts["unknown"],
            "OSM lit=no": counts["lit_no_osm"],
            "Dane rozbieżne": counts["conflict_osm_no_gesut"],
            "Koszt optymalizacji": round(route["cost"], 2),
        })
    return pd.DataFrame(rows)


def add_network_layers(m, features):
    for status_key, meta in STATUS.items():
        subset = [
            feature for feature in features
            if feature["properties"]["lit_status"] == status_key
        ]
        if not subset:
            continue
        group = folium.FeatureGroup(
            name=f'{meta["short"]} ({len(subset):,})',
            show=(status_key in ("lit_yes_osm", "gesut_nearby", "unknown")),
        )
        folium.GeoJson(
            {"type": "FeatureCollection", "features": subset},
            style_function=lambda feature, color=meta["color"]: {
                "color": color, "weight": 2.4, "opacity": 0.82,
            },
            highlight_function=lambda feature: {
                "weight": 4.5, "opacity": 1.0,
            },
            tooltip=folium.GeoJsonTooltip(
                fields=["edge_key", "lit_status"],
                aliases=["Id odcinka:", "Status:"],
                sticky=False,
            ),
        ).add_to(group)
        group.add_to(m)


# ---------------------------------------------------------------------
# Stan aplikacji
# ---------------------------------------------------------------------
for key, default in {
    "point_a": None,
    "point_b": None,
    "routes": None,
    "last_click": None,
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
except Exception as exc:
    st.error("Nie udało się odczytać zasięgu sieci z PostGIS. Sprawdź widok v_m3_segments.")
    st.exception(exc)
    st.stop()

# Górne wskaźniki
a, b, c, d = st.columns(4)
for col, label, value in [
    (a, "Odcinki sieci", f'{extent["count"]:,}'.replace(",", " ")),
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
    st.caption("Widoczność poszczególnych statusów zmienisz również w kontrolce warstw na mapie.")
    st.markdown("### 3. Parametry")
    st.caption(f"Maksymalna odległość dopasowania punktu: **{MAX_SNAP_M:.0f} m**")
    st.caption("Punkty są dopasowywane do najbliższego istniejącego węzła grafu.")
    st.divider()
    st.markdown("### Legenda statusów")
    for key, meta in STATUS.items():
        st.markdown(
            f'<div class="legend-row"><span class="legend-dot" '
            f'style="background:{meta["color"]}"></span>{meta["label"]}</div>',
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
        st.rerun()

    st.markdown(
        '<div class="hint">Wybierz tryb A lub B, a następnie kliknij odpowiednie '
        'miejsce na mapie. Znacznik zostanie dopasowany do najbliższego węzła grafu.</div>',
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

        # Podkłady mapowe: OSM jako domyślny, alternatywnie jasny i satelitarny.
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
            attr='© OpenStreetMap contributors © CARTO',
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

        # Ramka pokazuje rzeczywisty zasięg danych sieciowych z widoku M3.
        folium.Rectangle(
            bounds=extent["raw_bounds"],
            color="#0f6470",
            weight=2,
            opacity=0.9,
            fill=False,
            dash_array="7, 6",
            tooltip="Zasięg sieci w bazie PostGIS",
        ).add_to(m)

        if show_network:
            network = load_network()
            add_network_layers(m, network)

        # Zaznaczenie kliknięcia oraz punktu grafowego po snapowaniu.
        for key, label, color in (
            ("point_a", "A", "#16a36a"),
            ("point_b", "B", "#2563eb"),
        ):
            point = st.session_state[key]
            if point:
                folium.CircleMarker(
                    [point["clicked_lat"], point["clicked_lon"]],
                    radius=8, color="white", weight=3,
                    fill=True, fill_color=color, fill_opacity=1,
                    tooltip=f"Punkt {label} · miejsce kliknięcia",
                ).add_to(m)
                folium.CircleMarker(
                    [point["lat"], point["lon"]],
                    radius=4, color="#17243a", weight=1,
                    fill=True, fill_color=color, fill_opacity=1,
                    tooltip=f"Punkt {label} · węzeł grafu OSM",
                ).add_to(m)
                folium.PolyLine(
                    [[point["clicked_lat"], point["clicked_lon"]],
                     [point["lat"], point["lon"]]],
                    color=color, weight=2, dash_array="4, 5", opacity=0.9,
                ).add_to(m)

        if st.session_state.routes:
            for label, route in st.session_state.routes.items():
                coords = [[n["lat"], n["lon"]] for n in route["nodes"]]
                folium.PolyLine(
                    coords,
                    color=ROUTE_COLORS[label],
                    weight=6 if label == "Najkrótsza trasa" else 5,
                    opacity=0.92,
                    tooltip=f'{label}: {route["length_m"]:.1f} m',
                ).add_to(m)

        folium.LayerControl(collapsed=False, position="topright").add_to(m)
        Fullscreen(position="topleft").add_to(m)
        MousePosition(
            position="bottomleft",
            separator=" | ",
            prefix="WGS84",
            num_digits=5,
        ).add_to(m)
        m.fit_bounds(extent["bounds"])

        map_result = st_folium(
            m,
            height=690,
            use_container_width=True,
            returned_objects=["last_clicked"],
            key="smart_city_map_v2",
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
    for col, label, route in zip(
        cols,
        ["Najkrótsza trasa", "Uwzględnienie informacji o oświetleniu", "Wariant testowy – większa kara"],
        [routes.get("Najkrótsza trasa"), routes.get("Uwzględnienie informacji o oświetleniu"), routes.get("Wariant testowy – większa kara")],
    ):
        if route:
            col.markdown(
                f'<div class="metric-card"><div class="metric-label">{label}</div>'
                f'<div class="metric-value">{route["length_m"]:.1f} m</div>'
                f'<div class="small-note">{route["segments"]} odcinków · koszt {route["cost"]:.1f}</div></div>',
                unsafe_allow_html=True,
            )

    if shortest:
        for label, route in routes.items():
            if label != "Najkrótsza trasa":
                delta = route["length_m"] - shortest["length_m"]
                pct = (delta / shortest["length_m"] * 100) if shortest["length_m"] else 0
                st.caption(f'{label}: różnica względem najkrótszej trasy {delta:+.1f} m ({pct:+.1f}%).')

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
      na odcinku. „GESUT blisko” oznacza bliskość zdigitalizowanego punktu, a nie
      potwierdzenie oświetlenia. Wynik nie stanowi certyfikowanej oceny bezpieczeństwa.
    </div>
    """,
    unsafe_allow_html=True,
)
