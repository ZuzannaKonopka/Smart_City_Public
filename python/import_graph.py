import os
import psycopg2
from psycopg2.extras import RealDictCursor
from neo4j import GraphDatabase

PG_CONFIG = {
    "host": "localhost",
    "port": 5433,
    "database": "osm",
    "user": "postgres",
    "password": "postgres"
}

MEMGRAPH_URI = "bolt://localhost:7687"
BATCH_SIZE = 1000


def batches(items, size):
    for i in range(0, len(items), size):
        yield items[i:i + size]


def main():
    with psycopg2.connect(**PG_CONFIG) as pg:
        with pg.cursor(cursor_factory=RealDictCursor) as cur:
            cur.execute("""
                SELECT *
                FROM v_m3_segments
                ORDER BY way_id, sequence_id
            """)
            segments = cur.fetchall()

    nodes = {}

    for row in segments:
        nodes[row["source_id"]] = {
            "osm_id": row["source_id"],
            "lon": row["source_lon"],
            "lat": row["source_lat"]
        }
        nodes[row["target_id"]] = {
            "osm_id": row["target_id"],
            "lon": row["target_lon"],
            "lat": row["target_lat"]
        }

    edges = [
        {
            "edge_key": row["edge_key"],
            "source_id": row["source_id"],
            "target_id": row["target_id"],
            "way_id": row["way_id"],
            "length_m": float(row["length_m"]),
            "lit_status": row["lit_status"],
            "routing_cost": float(row["routing_cost"])
        }
        for row in segments
    ]

    with GraphDatabase.driver(MEMGRAPH_URI) as driver:
        with driver.session() as session:

            # Pełne odtworzenie grafu.
            session.run(
                "MATCH (n) DETACH DELETE n"
            ).consume()

            # Import węzłów.
            for batch in batches(list(nodes.values()), BATCH_SIZE):
                session.run("""
                    UNWIND $rows AS row
                    MERGE (n:OSMNode {osm_id: row.osm_id})
                    SET n.lon = row.lon,
                        n.lat = row.lat
                """, rows=batch).consume()

            # Import odcinków.
            for batch in batches(edges, BATCH_SIZE):
                session.run("""
                    UNWIND $rows AS row
                    MATCH (a:OSMNode {osm_id: row.source_id})
                    MATCH (b:OSMNode {osm_id: row.target_id})
                    MERGE (a)-[r:SEGMENT {
                        edge_key: row.edge_key
                    }]->(b)
                    SET r.way_id = row.way_id,
                        r.length_m = row.length_m,
                        r.lit_status = row.lit_status,
                        r.routing_cost = row.routing_cost
                """, rows=batch).consume()

        driver.verify_connectivity()

    print(f"Zaimportowano węzły: {len(nodes)}")
    print(f"Zaimportowano odcinki: {len(edges)}")


if __name__ == "__main__":
    main()