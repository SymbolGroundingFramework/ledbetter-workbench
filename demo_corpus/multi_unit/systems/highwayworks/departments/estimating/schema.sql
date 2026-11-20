-- HighwayWorks Estimating: local operational schema.
CREATE TABLE customer (
    customer_id   INTEGER PRIMARY KEY,
    account_name  VARCHAR(120) NOT NULL,
    segment       VARCHAR(40)
);

CREATE TABLE road_project (
    road_project_id INTEGER PRIMARY KEY,
    road_name    VARCHAR(120) NOT NULL,
    customer_id            INTEGER REFERENCES customer(customer_id),
    status                 VARCHAR(20)
);
