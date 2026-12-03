import psycopg2
from neo4j import GraphDatabase
import os


PG_CONFIG = {
    "host": "localhost",
    "port": 5433,
    "database": "osm",
    "user": "postgres",
    "password": "postgres",
}

MEMGRAPH_URI = os.getenv("MEMGRAPH_URI", "bolt://localhost:7687")
MEMGRAPH_USER = os.getenv("MEMGRAPH_USER", "")
MEMGRAPH_PASSWORD = os.getenv("MEMGRAPH_PASSWORD", "")

auth = (MEMGRAPH_USER, MEMGRAPH_PASSWORD) if MEMGRAPH_USER else None

driver = GraphDatabase.driver(
    MEMGRAPH_URI,
    auth=auth
)

BATCH_SIZE = 1000


def main():
    pg_conn = psycopg2.connect(**PG_CONFIG)
    driver = GraphDatabase.driver(
        MEMGRAPH_URI,
        auth=(MEMGRAPH_USER, MEMGRAPH_PASSWORD)
    )

    try:
        with pg_conn.cursor() as cursor:
            cursor.execute("""
                SELECT edge_key, routing_cost_test
                FROM v_m3_segments_test
                ORDER BY edge_key
            """)
            rows = cursor.fetchall()

        updated = 0

        with driver.session() as session:
            for i in range(0, len(rows), BATCH_SIZE):
                batch = [
                    {"edge_key": edge_key, "cost": float(cost)}
                    for edge_key, cost in rows[i:i + BATCH_SIZE]
                ]

                result = session.run("""
                    UNWIND $rows AS row
                    MATCH ()-[r:SEGMENT {edge_key: row.edge_key}]->()
                    SET r.routing_cost_test = row.cost
                    RETURN count(r) AS updated
                """, rows=batch)

                updated += result.single()["updated"]

        print(f"Liczba odcinków zaktualizowanych: {updated}")

    finally:
        pg_conn.close()
        driver.close()


if __name__ == "__main__":
    main()
