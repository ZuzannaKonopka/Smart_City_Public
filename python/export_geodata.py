"""Eksport i kontrola przestrzenna sieci M3 z wykorzystaniem GeoPandas."""

import os
from pathlib import Path

import geopandas as gpd
import matplotlib.pyplot as plt
import pandas as pd
import psycopg2

PG = {
    "host": os.getenv("PG_HOST", "localhost"),
    "port": int(os.getenv("PG_PORT", "5433")),
    "dbname": os.getenv("PG_DATABASE", "osm"),
    "user": os.getenv("PG_USER", "postgres"),
    "password": os.getenv("PG_PASSWORD", "postgres"),
}

OUT = Path("data/processed")

STATUS_LABELS = {
    "lit_yes_osm": "Oświetlenie oznaczone w OSM",
    "gesut_nearby": "Obiekt GESUT w pobliżu odcinka",
    "unknown": "Brak potwierdzenia w danych OSM i GESUT",
    "lit_no_osm": "Brak oświetlenia według OSM",
    "conflict_osm_no_gesut": "Rozbieżność: OSM i GESUT",
}


def main():
    OUT.mkdir(parents=True, exist_ok=True)

    sql = """
        SELECT
            edge_key, way_id, sequence_id, source_id, target_id,
            length_m, routing_cost, lit_status,
            ST_SetSRID(
                ST_MakeLine(
                    ST_MakePoint(source_lon, source_lat),
                    ST_MakePoint(target_lon, target_lat)
                ), 4326
            ) AS geom
        FROM v_m3_segments
        ORDER BY way_id, sequence_id
    """

    # 1. Odczyt danych przestrzennych z PostGIS do GeoDataFrame.
    with psycopg2.connect(**PG) as conn:
        gdf = gpd.read_postgis(sql, conn, geom_col="geom")

    if gdf.empty:
        raise RuntimeError("Widok v_m3_segments nie zawiera odcinków.")

    if gdf.crs is None:
        raise RuntimeError("Dane przestrzenne nie mają zdefiniowanego CRS.")

    print("=== GEOPANDAS ===")
    print(f"Wersja biblioteki: {gpd.__version__}")
    print(f"Liczba odcinków: {len(gdf)}")
    print(f"Układ współrzędnych źródłowych: {gdf.crs}")

    # 2. Przekształcenie geometrii do układu metrycznego EPSG:2180.
    projected = gdf.to_crs("EPSG:2180")

    # 3. Niezależne obliczenie długości odcinków przez GeoPandas.
    projected["length_geopandas_m"] = projected.geometry.length
    projected["length_difference_m"] = (
        projected["length_geopandas_m"] - projected["length_m"]
    ).abs()

    max_difference = projected["length_difference_m"].max()
    mean_difference = projected["length_difference_m"].mean()

    print(f"Układ po transformacji: {projected.crs}")
    print(f"Średnia długość odcinka: {projected['length_geopandas_m'].mean():.3f} m")
    print(f"Maksymalna różnica względem PostGIS: {max_difference:.4f} m")
    print(f"Średnia różnica względem PostGIS: {mean_difference:.4f} m")

    # 4. Eksport warstwy przestrzennej do GeoPackage.
    gdf["status_label"] = (
        gdf["lit_status"].map(STATUS_LABELS).fillna(gdf["lit_status"])
    )

    gdf["length_geopandas_m"] = projected["length_geopandas_m"].values
    gdf["length_difference_m"] = projected["length_difference_m"].values

    gpkg = OUT / "m3_segments.gpkg"
    gdf.to_file(gpkg, layer="segments", driver="GPKG", index=False)

    # 5. Zestawienie statystyczne według statusów oświetlenia.
    summary = (
        gdf.groupby(["lit_status", "status_label"], dropna=False)
        .agg(
            segment_count=("edge_key", "count"),
            total_length_m=("length_geopandas_m", "sum"),
            mean_length_m=("length_geopandas_m", "mean"),
        )
        .reset_index()
    )

    summary["share_pct"] = (
        100 * summary["segment_count"] / len(gdf)
    )

    summary.to_csv(
        OUT / "m3_status_summary.csv",
        index=False,
        encoding="utf-8-sig",
    )

    # 6. Eksport kontroli długości obliczonych przez GeoPandas.
    validation = gdf[
        [
            "edge_key",
            "length_m",
            "length_geopandas_m",
            "length_difference_m",
        ]
    ]

    validation.to_csv(
        OUT / "m3_geopandas_validation.csv",
        index=False,
        encoding="utf-8-sig",
    )

    # 7. Utworzenie mapy tematycznej na podstawie geometrii EPSG:2180.
    ax = projected.plot(
        column="lit_status",
        categorical=True,
        legend=True,
        linewidth=0.8,
        figsize=(12, 10),
    )

    ax.set_title("Sieć piesza – klasy informacji o oświetleniu")
    ax.set_axis_off()

    plt.tight_layout()
    plt.savefig(
        OUT / "m3_status_map.png",
        dpi=220,
        bbox_inches="tight",
    )
    plt.close()

    print("\n=== ZAPISANE WYNIKI ===")
    print(f"GeoPackage: {gpkg}")
    print(f"Statystyki: {OUT / 'm3_status_summary.csv'}")
    print(f"Kontrola długości: {OUT / 'm3_geopandas_validation.csv'}")
    print(f"Mapa: {OUT / 'm3_status_map.png'}")


if __name__ == "__main__":
    main()