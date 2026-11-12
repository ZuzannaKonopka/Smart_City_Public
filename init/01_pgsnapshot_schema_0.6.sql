-- Osmosis snapshot PostgreSQL schema, version 0.6.
-- This file is executed only when the PostGIS data volume is initialized.

DROP TABLE IF EXISTS actions;
DROP TABLE IF EXISTS users;
DROP TABLE IF EXISTS nodes;
DROP TABLE IF EXISTS ways;
DROP TABLE IF EXISTS way_nodes;
DROP TABLE IF EXISTS relations;
DROP TABLE IF EXISTS relation_members;
DROP TABLE IF EXISTS schema_info;
DROP FUNCTION IF EXISTS osmosisUpdate();

CREATE TABLE schema_info (version integer NOT NULL);
CREATE TABLE users (id int NOT NULL, name text NOT NULL);

CREATE TABLE nodes (
    id bigint NOT NULL,
    version int NOT NULL,
    user_id int NOT NULL,
    tstamp timestamp without time zone NOT NULL,
    changeset_id bigint NOT NULL,
    tags hstore
);
SELECT AddGeometryColumn('nodes', 'geom', 4326, 'POINT', 2);

CREATE TABLE ways (
    id bigint NOT NULL,
    version int NOT NULL,
    user_id int NOT NULL,
    tstamp timestamp without time zone NOT NULL,
    changeset_id bigint NOT NULL,
    tags hstore,
    nodes bigint[]
);

CREATE TABLE way_nodes (
    way_id bigint NOT NULL,
    node_id bigint NOT NULL,
    sequence_id int NOT NULL
);

CREATE TABLE relations (
    id bigint NOT NULL,
    version int NOT NULL,
    user_id int NOT NULL,
    tstamp timestamp without time zone NOT NULL,
    changeset_id bigint NOT NULL,
    tags hstore
);

CREATE TABLE relation_members (
    relation_id bigint NOT NULL,
    member_id bigint NOT NULL,
    member_type character(1) NOT NULL,
    member_role text NOT NULL,
    sequence_id int NOT NULL
);

INSERT INTO schema_info (version) VALUES (6);

ALTER TABLE ONLY schema_info ADD CONSTRAINT pk_schema_info PRIMARY KEY (version);
ALTER TABLE ONLY users ADD CONSTRAINT pk_users PRIMARY KEY (id);
ALTER TABLE ONLY nodes ADD CONSTRAINT pk_nodes PRIMARY KEY (id);
ALTER TABLE ONLY ways ADD CONSTRAINT pk_ways PRIMARY KEY (id);
ALTER TABLE ONLY way_nodes ADD CONSTRAINT pk_way_nodes PRIMARY KEY (way_id, sequence_id);
ALTER TABLE ONLY relations ADD CONSTRAINT pk_relations PRIMARY KEY (id);
ALTER TABLE ONLY relation_members ADD CONSTRAINT pk_relation_members PRIMARY KEY (relation_id, sequence_id);

CREATE INDEX idx_nodes_geom ON nodes USING gist (geom);
CREATE INDEX idx_way_nodes_node_id ON way_nodes USING btree (node_id);
CREATE INDEX idx_relation_members_member_id_and_type ON relation_members USING btree (member_id, member_type);

ALTER TABLE ONLY nodes CLUSTER ON idx_nodes_geom;
ALTER TABLE ONLY way_nodes CLUSTER ON pk_way_nodes;
ALTER TABLE ONLY relation_members CLUSTER ON pk_relation_members;

CREATE OR REPLACE FUNCTION unnest_bbox_way_nodes() RETURNS void AS $$
DECLARE
    wayNodes ways.nodes%TYPE;
BEGIN
    FOR wayNodes IN SELECT bw.nodes FROM bbox_ways bw LOOP
        FOR i IN 1 .. array_upper(wayNodes, 1) LOOP
            INSERT INTO bbox_way_nodes (id) VALUES (wayNodes[i]);
        END LOOP;
    END LOOP;
END;
$$ LANGUAGE plpgsql;

CREATE FUNCTION osmosisUpdate() RETURNS void AS $$
BEGIN
END;
$$ LANGUAGE plpgsql;

ALTER TABLE way_nodes ALTER COLUMN way_id SET (n_distinct = -0.08);
ALTER TABLE way_nodes ALTER COLUMN node_id SET (n_distinct = -0.83);
ALTER TABLE way_nodes ALTER COLUMN sequence_id SET (n_distinct = 2000);
ALTER TABLE relation_members ALTER COLUMN relation_id SET (n_distinct = -0.09);
ALTER TABLE relation_members ALTER COLUMN member_id SET (n_distinct = -0.62);
ALTER TABLE relation_members ALTER COLUMN member_role SET (n_distinct = 6500);
ALTER TABLE relation_members ALTER COLUMN sequence_id SET (n_distinct = 10000);
