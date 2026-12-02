
"""Porównanie Memgraph WSHORTEST i pgRouting dla punktów wybranych na mapie."""
import os
import time

import pandas as pd
import psycopg2
import streamlit as st
from neo4j import GraphDatabase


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

WEIGHTS = {
    "Najkrótsza": "length_m",
    "Podstawowe wagi": "routing_cost",
    "Wzmocnione wagi": "routing_cost_test",
}

STATUS = {
    "lit_yes_osm": "Oświetlone (OSM)",
    "gesut_nearby": "Punkt GESUT w pobliżu",
    "unknown": "Niezweryfikowane",
    "lit_no_osm": "Nieoświetlone (OSM)",
    "conflict_osm_no_gesut": "Rozbieżność źródeł",
}


# ---------------------------------------------------------------------
# Styl – zgodny z główną aplikacją
# ---------------------------------------------------------------------

st.markdown(
    """
    <style>
      @import url('https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Manrope:wght@600;700;800&display=swap');

      html, body, [class*="css"] {
        font-family: 'DM Sans', sans-serif;
      }

      .stApp {
        background: #f5f7fb;
      }

      [data-testid="stHeader"] {
        background: rgba(245,247,251,.92);
      }

      [data-testid="stSidebar"] {
        background: #111827;
      }

      [data-testid="stSidebar"] * {
        color: #eef2f7 !important;
      }

      [data-testid="stSidebar"] [data-testid="stMarkdownContainer"] p {
        color: #cbd5e1 !important;
      }

      .block-container {
        padding-top: 1.35rem;
        padding-bottom: 2rem;
        max-width: 1600px;
      }

      .hero {
        background: linear-gradient(115deg,#101d35 0%,#173b58 55%,#176b73 100%);
        border-radius: 20px;
        padding: 25px 30px;
        color: white;
        box-shadow: 0 12px 30px rgba(17,35,60,.13);
        margin-bottom: 20px;
      }

      .hero-kicker {
        color: #9edbd6;
        text-transform: uppercase;
        letter-spacing: .13em;
        font-size: 11px;
        font-weight: 700;
        margin-bottom: 7px;
      }

      .hero h1 {
        font-family: 'Manrope', sans-serif;
        font-size: 27px;
        line-height: 1.2;
        font-weight: 800;
        margin: 0 0 8px 0;
        color: white;
      }

      .hero p {
        color: #d7e5ef;
        margin: 0;
        font-size: 14px;
      }

      .section-title {
        font-family: 'Manrope', sans-serif;
        color: #17243a;
        font-size: 17px;
        font-weight: 800;
        margin: 12px 0 10px 0;
      }

      .metric-card {
        background: white;
        border: 1px solid #e6ebf2;
        border-radius: 14px;
        padding: 14px 16px;
        min-height: 85px;
        box-shadow: 0 3px 12px rgba(20,40,70,.035);
        margin-bottom: 8px;
      }

      .metric-label {
        color: #64748b;
        font-size: 11px;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: .06em;
      }

      .metric-value {
        color: #17243a;
        font-family: 'Manrope', sans-serif;
        font-size: 21px;
        font-weight: 800;
        margin-top: 5px;
      }

      .small-note {
        color: #64748b;
        font-size: 11px;
        margin-top: 4px;
      }

      .hint {
        background: #edf5f8;
        border-left: 3px solid #159bb5;
        border-radius: 8px;
        padding: 10px 12px;
        color: #365266;
        font-size: 12px;
        margin: 8px 0 12px 0;
      }

      div[data-testid="stButton"] button[kind="primary"] {
        background: #137b80;
        border: 0;
        border-radius: 10px;
        font-weight: 700;
      }

      div[data-testid="stButton"] button {
        border-radius: 10px;
      }

      div[data-testid="stDataFrame"] {
        background: white;
        border-radius: 12px;
      }

      footer {
        visibility: hidden;
      }
    </style>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------
# Funkcje pomocnicze
# ---------------------------------------------------------------------

def run_memgraph(driver, start_id, end_id, weight):
    query = f"""
    MATCH (s:OSMNode {{osm_id: $start_id}}),
          (t:OSMNode {{osm_id: $end_id}})
    MATCH p = (s)-[:SEGMENT *WSHORTEST (r, n | r.{weight}) total_cost]-(t)
    RETURN total_cost, p
    """

    with driver.session() as session:
        record = session.run(
            query,
            start_id=int(start_id),
            end_id=int(end_id),
        ).single()

    if record is None:
        return None

    edges = [dict(rel) for rel in record["p"].relationships]
    statuses = [edge.get("lit_status", "unknown") for edge in edges]

    return {
        "cost": float(record["total_cost"]),
        "length_m": sum(float(edge["length_m"]) for edge in edges),
        "segments": len(edges),
        "edge_keys": [edge.get("edge_key") for edge in edges],
        "statuses": statuses,
    }


def run_pgrouting(conn, start_id, end_id, weight):
    edge_sql = (
        "SELECT id, source, target, "
        f"{weight} AS cost, {weight} AS reverse_cost "
        "FROM v_m4_pgr_edges"
    )

    sql = """
        SELECT e.edge_key, e.length_m, e.lit_status, d.cost
        FROM pgr_dijkstra(%s, %s, %s, directed := false) d
        JOIN v_m4_pgr_edges e ON e.id = d.edge
        WHERE d.edge <> -1
        ORDER BY d.path_seq
    """

    with conn.cursor() as cur:
        cur.execute(sql, (edge_sql, int(start_id), int(end_id)))
        rows = cur.fetchall()

    if not rows:
        return None

    return {
        "cost": sum(float(row[3]) for row in rows),
        "length_m": sum(float(row[1]) for row in rows),
        "segments": len(rows),
        "edge_keys": [row[0] for row in rows],
        "statuses": [row[2] for row in rows],
    }


def status_summary(statuses):
    return {
        key: statuses.count(key)
        for key in STATUS
    }


def point_card(point, label, color):
    if not point:
        st.markdown(
            f"""
            <div class="metric-card">
              <div class="metric-label">{label}</div>
              <div class="metric-value" style="font-size:17px;color:#94a3b8">
                Nie wybrano
              </div>
              <div class="small-note">Wybierz punkt na mapie głównej</div>
            </div>
            """,
            unsafe_allow_html=True,
        )
        return

    st.markdown(
        f"""
        <div class="metric-card">
          <div class="metric-label">{label}</div>
          <div class="metric-value" style="font-size:19px;color:{color}">
            OSM {point["osm_id"]}
          </div>
          <div class="small-note">
            Węzeł grafu: {point["lat"]:.6f}, {point["lon"]:.6f}
          </div>
          <div class="small-note">
            Miejsce kliknięcia:
            {point["clicked_lat"]:.6f}, {point["clicked_lon"]:.6f}
          </div>
          <div class="small-note">
            Odległość snapowania: {point["distance_m"]:.1f} m
          </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ---------------------------------------------------------------------
# Nagłówek
# ---------------------------------------------------------------------

st.markdown(
    """
    <div class="hero">
      <div class="hero-kicker">Smart City · AGH Kraków · Analiza M4</div>
      <h1>Porównanie silników routingu</h1>
      <p>
        Porównanie wyników Memgraph WSHORTEST i pgRouting
        dla tych samych punktów, sieci i wariantów kosztu.
      </p>
    </div>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------
# Punkty A i B – pobierane z głównej mapy
# ---------------------------------------------------------------------

point_a = st.session_state.get("point_a")
point_b = st.session_state.get("point_b")

st.markdown(
    '<div class="section-title">Punkty trasy</div>',
    unsafe_allow_html=True,
)

col_a, col_b = st.columns(2, gap="large")

with col_a:
    point_card(point_a, "Punkt A · początek trasy", "#16a36a")

with col_b:
    point_card(point_b, "Punkt B · koniec trasy", "#2563eb")


# ---------------------------------------------------------------------
# Obsługa wyboru punktów
# ---------------------------------------------------------------------

ready = point_a is not None and point_b is not None

action_col1, action_col2 = st.columns([1, 2])

with action_col1:
    if ready:
        if st.button("Zamień punkty A ↔ B", use_container_width=True):
            st.session_state["point_a"], st.session_state["point_b"] = (
                st.session_state["point_b"],
                st.session_state["point_a"],
            )
            st.session_state["m4_routing_comparison"] = None
            st.session_state["m4_comparison_points"] = None
            st.rerun()

with action_col2:
    if st.button(
        "Wróć do mapy i wybierz punkty",
        use_container_width=True,
    ):
        st.switch_page("Mapa_tras_pieszych.py")


if not ready:
    st.info(
        "Aby porównać silniki routingu, najpierw wybierz punkty A i B "
        "na mapie głównej. Nie musisz wpisywać identyfikatorów OSM ręcznie."
    )
    st.stop()

if int(point_a["osm_id"]) == int(point_b["osm_id"]):
    st.warning(
        "Punkty A i B zostały dopasowane do tego samego węzła grafu. "
        "Wybierz inne miejsca na mapie."
    )
    st.stop()


st.markdown(
    """
    <div class="hint">
      Porównanie wykorzystuje identyfikatory węzłów OSM uzyskane podczas
      snapowania punktów na mapie głównej. Oba silniki otrzymują te same
      punkty początkowe i końcowe.
    </div>
    """,
    unsafe_allow_html=True,
)


# ---------------------------------------------------------------------
# Obliczanie tras
# ---------------------------------------------------------------------

start_id = int(point_a["osm_id"])
end_id = int(point_b["osm_id"])

if st.button(
    "Porównaj Memgraph i pgRouting",
    type="primary",
    use_container_width=True,
):
    auth = (MG_USER, MG_PASSWORD) if MG_USER else None
    rows = []

    try:
        with psycopg2.connect(**PG) as conn, GraphDatabase.driver(
            MG_URI,
            auth=auth,
        ) as driver:

            driver.verify_connectivity()

            with conn.cursor() as cur:
                cur.execute("SELECT pgr_version()")
                pgr_version = cur.fetchone()[0]

            st.caption(f"Używana wersja pgRouting: {pgr_version}")

            progress = st.progress(
                0,
                text="Obliczanie tras w obu silnikach...",
            )

            total = len(WEIGHTS) * 2
            completed = 0

            for label, weight in WEIGHTS.items():
                for engine in ("Memgraph", "pgRouting"):
                    started = time.perf_counter()

                    if engine == "Memgraph":
                        route = run_memgraph(
                            driver,
                            start_id,
                            end_id,
                            weight,
                        )
                    else:
                        route = run_pgrouting(
                            conn,
                            start_id,
                            end_id,
                            weight,
                        )

                    elapsed = (time.perf_counter() - started) * 1000

                    if route is None:
                        rows.append({
                            "Silnik": engine,
                            "Wariant": label,
                            "Status": "Brak ścieżki",
                            "Długość [m]": None,
                            "Koszt": None,
                            "Odcinki": None,
                            "Czas [ms]": round(elapsed, 3),
                        })
                    else:
                        rows.append({
                            "Silnik": engine,
                            "Wariant": label,
                            "Status": "OK",
                            "Długość [m]": round(route["length_m"], 2),
                            "Koszt": round(route["cost"], 2),
                            "Odcinki": route["segments"],
                            "Czas [ms]": round(elapsed, 3),
                            "Sygnatura trasy": "|".join(
                                str(x) for x in route["edge_keys"]
                            ),
                            **status_summary(route["statuses"]),
                        })

                    completed += 1
                    progress.progress(
                        completed / total,
                        text=f"Obliczanie tras... {completed}/{total}",
                    )

            progress.empty()

        st.session_state["m4_routing_comparison"] = pd.DataFrame(rows)
        st.session_state["m4_comparison_points"] = (start_id, end_id)

    except Exception as exc:
        st.error(
            "Nie udało się wykonać porównania. Sprawdź dostępność "
            "Memgraph, pgRouting oraz widok v_m4_pgr_edges."
        )
        st.exception(exc)


# ---------------------------------------------------------------------
# Wyniki
# ---------------------------------------------------------------------

df = st.session_state.get("m4_routing_comparison")
comparison_points = st.session_state.get("m4_comparison_points")

# Nie pokazuj wyników obliczonych dla innych punktów.
if df is not None and comparison_points != (start_id, end_id):
    st.warning(
        "Punkty A/B zostały zmienione. Poprzednie wyniki dotyczą "
        "innej pary punktów. Wykonaj porównanie ponownie."
    )
    df = None


if df is not None:
    st.divider()

    st.markdown(
        '<div class="section-title">Wyniki porównania</div>',
        unsafe_allow_html=True,
    )

    successful = df[df["Status"] == "OK"]

    if not successful.empty:
        fastest = successful.loc[
            successful["Czas [ms]"].idxmin()
        ]

        shortest = successful.loc[
            successful["Długość [m]"].idxmin()
        ]

        c1, c2, c3 = st.columns(3)

        for col, label, value in [
            (
                c1,
                "Najszybsze obliczenie",
                f'{fastest["Silnik"]} · {fastest["Czas [ms]"]:.2f} ms',
            ),
            (
                c2,
                "Najkrótsza wyznaczona trasa",
                f'{shortest["Długość [m]"]:.2f} m',
            ),
            (
                c3,
                "Liczba udanych obliczeń",
                f'{len(successful)} / {len(df)}',
            ),
        ]:
            col.markdown(
                f"""
                <div class="metric-card">
                  <div class="metric-label">{label}</div>
                  <div class="metric-value" style="font-size:18px">
                    {value}
                  </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

    st.dataframe(
        df.drop(columns=["Sygnatura trasy"], errors="ignore"),
        use_container_width=True,
        hide_index=True,
    )

    if not successful.empty:
        chart_col1, chart_col2 = st.columns(2, gap="large")

        with chart_col1:
            st.markdown("**Długość tras [m]**")

            length_chart = successful.pivot(
                index="Wariant",
                columns="Silnik",
                values="Długość [m]",
            )

            st.bar_chart(length_chart)

        with chart_col2:
            st.markdown("**Czas wykonania [ms]**")

            time_chart = successful.pivot(
                index="Wariant",
                columns="Silnik",
                values="Czas [ms]",
            )

            st.bar_chart(time_chart)

        # -------------------------------------------------------------
        # Zgodność przebiegu tras
        # -------------------------------------------------------------

        if "Sygnatura trasy" in successful.columns:
            st.markdown(
                '<div class="section-title">Zgodność przebiegu tras</div>',
                unsafe_allow_html=True,
            )

            signatures = successful.pivot(
                index="Wariant",
                columns="Silnik",
                values="Sygnatura trasy",
            )

            if {"Memgraph", "pgRouting"}.issubset(signatures.columns):
                for variant, row in signatures.iterrows():
                    if pd.isna(row["Memgraph"]) or pd.isna(row["pgRouting"]):
                        continue

                    same = row["Memgraph"] == row["pgRouting"]

                    if same:
                        st.success(
                            f"{variant}: oba silniki wyznaczyły "
                            "identyczny przebieg krawędzi."
                        )
                    else:
                        st.info(
                            f"{variant}: silniki wyznaczyły różne "
                            "przebiegi tras."
                        )

        # -------------------------------------------------------------
        # Struktura statusów
        # -------------------------------------------------------------

        status_columns = [
            key for key in STATUS
            if key in successful.columns
        ]

        if status_columns:
            st.markdown(
                '<div class="section-title">Statusy oświetlenia na trasach</div>',
                unsafe_allow_html=True,
            )

            status_df = successful[
                ["Silnik", "Wariant"] + status_columns
            ].copy()

            status_df["Wariant silnika"] = (
                status_df["Silnik"] + " · " + status_df["Wariant"]
            )

            status_chart = status_df.set_index(
                "Wariant silnika"
            )[status_columns]

            status_chart = status_chart.rename(
                columns=STATUS
            )

            st.bar_chart(status_chart)

    # -------------------------------------------------------------
    # Eksport
    # -------------------------------------------------------------

    st.download_button(
        "Pobierz wyniki CSV",
        df.drop(
            columns=["Sygnatura trasy"],
            errors="ignore",
        ).to_csv(index=False).encode("utf-8-sig"),
        file_name="m4_porownanie_silnikow.csv",
        mime="text/csv",
    )


# ---------------------------------------------------------------------
# Informacja końcowa
# ---------------------------------------------------------------------

st.divider()

st.markdown(
    """
    <div class="small-note">
      Porównanie obejmuje te same punkty A/B i trzy warianty kosztu.
      Koszty routingu są wagami eksperymentalnymi.
      Bliskość punktu GESUT nie potwierdza działania oświetlenia.
      Dopasowanie punktu do najbliższego węzła grafu jest przybliżeniem.
    </div>
    """,
    unsafe_allow_html=True,
)
