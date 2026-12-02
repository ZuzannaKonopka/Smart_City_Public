"""Eksport warstwy M3 z PostGIS do GeoPackage oraz statystyk i mapy."""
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
    with psycopg2.connect(**PG) as conn:
        gdf = gpd.read_postgis(sql, conn, geom_col="geom")

    if gdf.empty:
        raise RuntimeError("Widok v_m3_segments nie zawiera odcinków.")

    gdf["status_label"] = gdf["lit_status"].map(STATUS_LABELS).fillna(gdf["lit_status"])
    gpkg = OUT / "m3_segments.gpkg"
    gdf.to_file(gpkg, layer="segments", driver="GPKG", index=False)

    summary = (
        gdf.groupby(["lit_status", "status_label"], dropna=False)
        .agg(segment_count=("edge_key", "count"), total_length_m=("length_m", "sum"))
        .reset_index()
    )
    summary["share_pct"] = 100 * summary["segment_count"] / len(gdf)
    summary.to_csv(OUT / "m3_status_summary.csv", index=False, encoding="utf-8-sig")

    # Mapa poglądowa w układzie metrycznym.
    projected = gdf.to_crs("EPSG:2180")
    ax = projected.plot(
        column="lit_status",
        categorical=True,
        legend=True,
        linewidth=0.8,
        figsize=(12, 10),
        missing_kwds={"color": "lightgrey", "label": "Brak statusu"},
    )
    ax.set_title("Sieć piesza – klasy informacji o oświetleniu")
    ax.set_axis_off()
    plt.tight_layout()
    plt.savefig(OUT / "m3_status_map.png", dpi=220, bbox_inches="tight")
    plt.close()

    print(f"Odcinki: {len(gdf)}")
    print(f"GeoPackage: {gpkg}")
    print(f"Statystyki: {OUT / 'm3_status_summary.csv'}")
    print(f"Mapa: {OUT / 'm3_status_map.png'}")


if __name__ == "__main__":
    main()
