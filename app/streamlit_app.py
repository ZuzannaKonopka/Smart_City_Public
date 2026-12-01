import json
import os

import folium
import pandas as pd
import psycopg2
import streamlit as st
from folium.plugins import Fullscreen
from neo4j import GraphDatabase
from streamlit_folium import st_folium

st.set_page_config(page_title="Smart City – trasy piesze", page_icon="🗺️", layout="wide")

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
CENTER = [50.0675, 19.912]
BOUNDS = [[50.062, 19.897], [50.073, 19.927]]

STATUS = {
    "lit_yes_osm": ("OSM: lit=yes", "#238b45"),
    "gesut_nearby": ("Punkt GESUT do 15 m", "#41b6c4"),
    "unknown": ("Brak informacji", "#9e9e9e"),
    "lit_no_osm": ("OSM: lit=no", "#cb181d"),
    "conflict_osm_no_gesut": ("OSM: lit=no + GESUT blisko", "#f16913"),
}
WEIGHTS = {
    "Najkrótsza": "length_m",
    "Podstawowe wagi oświetlenia": "routing_cost",
    "Wzmocnione wagi testowe": "routing_cost_test",
}


def pg_connect():
    return psycopg2.connect(**PG)


def snap_to_node(lon, lat):
    """Dopasuj kliknięcie do najbliższego węzła używanego przez graf M3."""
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


@st.cache_data(ttl=300, show_spinner="Pobieranie sieci z PostGIS...")
def load_network():
    """Zbuduj GeoJSON z odcinków istniejącego widoku M3."""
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
    return {"type": "FeatureCollection", "features": features}


def calculate_route(start_id, end_id, weight):
    """Wyznacz jedną niezależną trasę w Memgraph."""
    if weight not in WEIGHTS.values():
        raise ValueError("Nieobsługiwane kryterium kosztu.")

    # weight pochodzi wyłącznie ze stałej WEIGHTS, a nie od użytkownika.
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


def count_statuses(route):
    counts = {key: 0 for key in STATUS}
    for edge in route["edges"]:
        status = edge["lit_status"]
        counts[status] = counts.get(status, 0) + 1
    return counts


def make_route_table(routes):
    rows = []
    for label, route in routes.items():
        c = count_statuses(route)
        rows.append({
            "Wariant": label,
            "Długość [m]": round(route["length_m"], 2),
            "Odcinki": route["segments"],
            "lit=yes": c["lit_yes_osm"],
            "GESUT blisko": c["gesut_nearby"],
            "Brak danych": c["unknown"],
            "lit=no": c["lit_no_osm"],
            "Dane sprzeczne": c["conflict_osm_no_gesut"],
            "Koszt optymalizacji": round(route["cost"], 2),
        })
    return pd.DataFrame(rows)


st.title("Smart City – wyznaczanie tras pieszych")
st.caption(
    "Wybierz dwa punkty na mapie. PostGIS dopasuje je do sieci, "
    "a Memgraph obliczy trzy warianty trasy."
)

with st.sidebar:
    st.subheader("Ustawienia")
    show_network = st.checkbox("Pokaż sieć i statusy oświetlenia", value=True)
    st.caption("Punkty są dopasowywane do najbliższego istniejącego węzła grafu.")
    st.caption(f"Maksymalna odległość dopasowania: {MAX_SNAP_M:.0f} m")

for key in ("point_a", "point_b", "routes", "last_click"):
    if key not in st.session_state:
        st.session_state[key] = None

map_col, controls_col = st.columns([3, 1], gap="large")

with controls_col:
    st.subheader("Wybór punktów")
    mode = st.radio(
        "Kliknięcie na mapie ustawi:",
        ["Punkt A – początek", "Punkt B – koniec"],
    )
    for key, label in (("point_a", "Punkt A"), ("point_b", "Punkt B")):
        point = st.session_state[key]
        if point:
            st.success(f"{label} · OSM ID {point['osm_id']}")
            st.write(f"Odległość dopasowania: {point['distance_m']:.1f} m")
        else:
            st.info(f"{label} – nie wybrano")

    ready = st.session_state.point_a is not None and st.session_state.point_b is not None
    run_routes = st.button(
        "Wyznacz trasy", type="primary",
        disabled=not ready, use_container_width=True,
    )
    if st.button("Wyczyść wybór", use_container_width=True):
        st.session_state.point_a = None
        st.session_state.point_b = None
        st.session_state.routes = None
        st.session_state.last_click = None
        st.rerun()

with map_col:
    st.subheader("Mapa obszaru badawczego")
    try:
        m = folium.Map(
            location=[50.0675, 19.912],
            zoom_start=15,
            tiles="CartoDB positron",
            control_scale=True,
        )
        m.fit_bounds(BOUNDS)
        Fullscreen(position="topright").add_to(m)

        if show_network:
            network = load_network()
            folium.GeoJson(
                network,
                name="Sieć – status informacji o oświetleniu",
                style_function=lambda feature: {
                    "color": STATUS.get(
                        feature["properties"]["lit_status"], ("", "#777777")
                    )[1],
                    "weight": 2,
                    "opacity": 0.65,
                },
                tooltip=folium.GeoJsonTooltip(
                    fields=["edge_key", "lit_status"],
                    aliases=["Odcinek:", "Status:"],
                ),
            ).add_to(m)

        for key, label, color in (
            ("point_a", "A", "green"), ("point_b", "B", "blue")
        ):
            point = st.session_state[key]
            if point:
                folium.Marker(
                    [point["clicked_lat"], point["clicked_lon"]],
                    tooltip=f"Punkt {label} – kliknięcie",
                    icon=folium.Icon(color=color),
                ).add_to(m)
                folium.CircleMarker(
                    [point["lat"], point["lon"]],
                    radius=5, color=color, fill=True,
                    tooltip=f"Punkt {label} – dopasowany węzeł grafu",
                ).add_to(m)

        if st.session_state.routes:
            route_colors = {
                "Najkrótsza": "#2563eb",
                "Podstawowe wagi oświetlenia": "#16a34a",
                "Wzmocnione wagi testowe": "#9333ea",
            }
            for label, route in st.session_state.routes.items():
                coords = [[n["lat"], n["lon"]] for n in route["nodes"]]
                folium.PolyLine(
                    coords, color=route_colors[label], weight=6, opacity=0.9,
                    tooltip=f"{label}: {route['length_m']:.1f} m",
                ).add_to(m)

        folium.LayerControl(collapsed=True).add_to(m)
        map_result = st_folium(
            m, height=650, use_container_width=True,
            returned_objects=["last_clicked"], key="routing_map",
        )
    except Exception as exc:
        st.error(
            "Nie można pobrać sieci z PostGIS. Sprawdź kontener "
            "smartcity_postgis i widok v_m3_segments."
        )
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
                        f"Najbliższy węzeł jest oddalony o {point['distance_m']:.1f} m. "
                        f"Limit wynosi {MAX_SNAP_M:.0f} m. Wybierz miejsce bliżej sieci."
                    )
                else:
                    target = "point_a" if mode.startswith("Punkt A") else "point_b"
                    st.session_state[target] = point
                    st.session_state.routes = None
                    st.rerun()
            except Exception as exc:
                st.error("Błąd dopasowania punktu w PostGIS.")
                st.exception(exc)

if run_routes:
    point_a = st.session_state.point_a
    point_b = st.session_state.point_b
    if point_a["osm_id"] == point_b["osm_id"]:
        st.warning("Punkty A i B zostały dopasowane do tego samego węzła grafu.")
    else:
        results, errors = {}, []
        progress = st.progress(0, text="Obliczanie tras w Memgraph...")
        for index, (label, weight) in enumerate(WEIGHTS.items(), start=1):
            try:
                route = calculate_route(
                    point_a["osm_id"], point_b["osm_id"], weight
                )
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
                "Nie znaleziono trasy. Sprawdź import grafu i przynależność "
                "punktów do tej samej składowej."
            )

if st.session_state.routes:
    st.divider()
    st.header("Porównanie tras")
    st.dataframe(
        make_route_table(st.session_state.routes),
        use_container_width=True,
        hide_index=True,
    )
    for label, route in st.session_state.routes.items():
        with st.expander(
            f"{label} – {route['length_m']:.1f} m",
            expanded=(label == "Najkrótsza"),
        ):
            c1, c2 = st.columns(2)
            c1.metric("Długość fizyczna", f"{route['length_m']:.1f} m")
            c2.metric("Liczba odcinków", route["segments"])
            c = count_statuses(route)
            chart = pd.DataFrame({
                "Liczba odcinków": list(c.values()),
                "Status": [STATUS[k][0] for k in c],
            }).set_index("Status")
            st.bar_chart(chart)

    st.download_button(
        "Pobierz porównanie tras (CSV)",
        make_route_table(st.session_state.routes).to_csv(index=False).encode("utf-8-sig"),
        file_name="porownanie_tras.csv",
        mime="text/csv",
    )

st.divider()
st.caption(
    "Ograniczenie: kliknięcie jest dopasowywane do najbliższego istniejącego "
    "węzła grafu, a nie do dowolnego punktu na geometrii odcinka. Status GESUT "
    "oznacza bliskość zdigitalizowanego punktu, nie potwierdzenie oświetlenia. "
    "Wynik nie jest certyfikowaną oceną bezpieczeństwa trasy."
)
