"""Walidacja geometrii odcinków M3 z użyciem Shapely i pyproj."""
import os
import csv
from pathlib import Path

import psycopg2
from pyproj import Transformer
from shapely.geometry import LineString
from shapely.ops import transform

PG = {
    "host": os.getenv("PG_HOST", "localhost"),
    "port": int(os.getenv("PG_PORT", "5433")),
    "dbname": os.getenv("PG_DATABASE", "osm"),
    "user": os.getenv("PG_USER", "postgres"),
    "password": os.getenv("PG_PASSWORD", "postgres"),
}
TOLERANCE_M = float(os.getenv("GEOMETRY_TOLERANCE_M", "0.05"))
OUT = Path("data/processed/m3_geometry_validation.csv")


def main():
    sql = """
        SELECT edge_key, source_lon, source_lat, target_lon, target_lat, length_m
        FROM v_m3_segments
        ORDER BY edge_key
    """
    transformer = Transformer.from_crs("EPSG:4326", "EPSG:2180", always_xy=True)
    rows_out = []
    invalid = 0
    max_delta = 0.0

    with psycopg2.connect(**PG) as conn, conn.cursor() as cur:
        cur.execute(sql)
        for edge_key, x1, y1, x2, y2, pg_length in cur.fetchall():
            line = LineString([(x1, y1), (x2, y2)])
            projected = transform(transformer.transform, line)
            delta = abs(projected.length - float(pg_length))
            valid = line.is_valid and not line.is_empty and projected.length > 0
            within_tolerance = delta <= TOLERANCE_M
            if not valid or not within_tolerance:
                invalid += 1
            max_delta = max(max_delta, delta)
            rows_out.append({
                "edge_key": edge_key,
                "shapely_valid": valid,
                "postgis_length_m": float(pg_length),
                "shapely_length_m": projected.length,
                "absolute_difference_m": delta,
                "within_tolerance": within_tolerance,
            })

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with OUT.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows_out[0].keys())
        writer.writeheader()
        writer.writerows(rows_out)

    print(f"Sprawdzone odcinki: {len(rows_out)}")
    print(f"Niepoprawne / poza tolerancją: {invalid}")
    print(f"Maksymalna różnica długości: {max_delta:.6f} m")
    print(f"Wyniki: {OUT}")


if __name__ == "__main__":
    main()
