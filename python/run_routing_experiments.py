"""Porównanie Memgraph WSHORTEST i pgRouting dla wielu par A/B."""
import csv
import os
import time
from pathlib import Path

import psycopg2
from neo4j import GraphDatabase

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
PAIRS_FILE = Path(os.getenv("ROUTING_PAIRS_FILE", "data/routing_pairs.csv"))
OUT_FILE = Path(os.getenv("ROUTING_RESULTS_FILE", "data/processed/routing_results.csv"))
WEIGHTS = {
    "shortest": "length_m",
    "basic_lighting": "routing_cost",
    "strong_lighting": "routing_cost_test",
}


def memgraph_route(driver, start_id, end_id, weight):
    query = f"""
    MATCH (s:OSMNode {{osm_id: $start_id}}),
          (t:OSMNode {{osm_id: $end_id}})
    MATCH p = (s)-[:SEGMENT *WSHORTEST (r, n | r.{weight}) total_cost]-(t)
    RETURN total_cost, p
    """
    record = driver.execute_query(
        query, start_id=int(start_id), end_id=int(end_id),
        database_=None
    ).records
    if not record:
        return None
    rec = record[0]
    path = rec["p"]
    edges = [dict(r) for r in path.relationships]
    return {
        "cost": float(rec["total_cost"]),
        "length_m": sum(float(e["length_m"]) for e in edges),
        "segments": len(edges),
        "statuses": [e.get("lit_status", "unknown") for e in edges],
    }


def pgr_route(conn, start_id, end_id, weight):
    edge_sql = (
        "SELECT id, source, target, "
        f"{weight} AS cost, {weight} AS reverse_cost "
        "FROM v_m4_pgr_edges"
    )
    sql = """
        SELECT e.length_m, e.lit_status, d.cost
        FROM pgr_dijkstra(%s, %s, %s, directed := false) AS d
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
        "cost": sum(float(r[2]) for r in rows),
        "length_m": sum(float(r[0]) for r in rows),
        "segments": len(rows),
        "statuses": [r[1] for r in rows],
    }


def main():
    if not PAIRS_FILE.exists():
        raise FileNotFoundError(f"Brak pliku z parami A/B: {PAIRS_FILE}")

    with PAIRS_FILE.open(newline="", encoding="utf-8-sig") as f:
        pairs = list(csv.DictReader(f))
    if not pairs:
        raise ValueError("Plik par A/B jest pusty.")

    auth = (MG_USER, MG_PASSWORD) if MG_USER else None
    results = []
    with psycopg2.connect(**PG) as pg, GraphDatabase.driver(MG_URI, auth=auth) as mg:
        mg.verify_connectivity()
        with pg.cursor() as cur:
            cur.execute("SELECT pgr_version()")
            print("pgRouting:", cur.fetchone()[0])

        for pair in pairs:
            pair_id = pair["pair_id"]
            start_id = int(pair["start_osm_id"])
            end_id = int(pair["end_osm_id"])
            label = pair.get("label", pair_id)

            for weight_name, weight_column in WEIGHTS.items():
                for engine in ("Memgraph", "pgRouting"):
                    t0 = time.perf_counter()
                    if engine == "Memgraph":
                        route = memgraph_route(mg, start_id, end_id, weight_column)
                    else:
                        route = pgr_route(pg, start_id, end_id, weight_column)
                    elapsed_ms = (time.perf_counter() - t0) * 1000

                    if route is None:
                        results.append({
                            "pair_id": pair_id, "label": label,
                            "start_osm_id": start_id, "end_osm_id": end_id,
                            "engine": engine, "weight": weight_name,
                            "status": "no_path", "length_m": None,
                            "cost": None, "segments": None,
                            "elapsed_ms": round(elapsed_ms, 3),
                        })
                        continue

                    status_counts = {
                        status: route["statuses"].count(status)
                        for status in sorted(set(route["statuses"]))
                    }
                    results.append({
                        "pair_id": pair_id, "label": label,
                        "start_osm_id": start_id, "end_osm_id": end_id,
                        "engine": engine, "weight": weight_name,
                        "status": "ok",
                        "length_m": round(route["length_m"], 3),
                        "cost": round(route["cost"], 3),
                        "segments": route["segments"],
                        "elapsed_ms": round(elapsed_ms, 3),
                        "lit_yes_osm": status_counts.get("lit_yes_osm", 0),
                        "gesut_nearby": status_counts.get("gesut_nearby", 0),
                        "unknown": status_counts.get("unknown", 0),
                        "lit_no_osm": status_counts.get("lit_no_osm", 0),
                        "conflict_osm_no_gesut": status_counts.get("conflict_osm_no_gesut", 0),
                    })

    OUT_FILE.parent.mkdir(parents=True, exist_ok=True)
    columns = sorted({key for row in results for key in row})
    with OUT_FILE.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=columns)
        writer.writeheader()
        writer.writerows(results)

    print(f"Zapisano {len(results)} wyników: {OUT_FILE}")


if __name__ == "__main__":
    main()
