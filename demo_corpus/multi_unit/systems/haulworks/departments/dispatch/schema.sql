-- Haulworks Dispatch: local operational schema.
CREATE TABLE customer (
    customer_id   INTEGER PRIMARY KEY,
    client_name  VARCHAR(120) NOT NULL,
    segment       VARCHAR(40) CHECK (segment IN ('retail','wholesale')),
    status        VARCHAR(20)
);

CREATE TABLE haul_project (
    haul_project_id INTEGER PRIMARY KEY,
    route_name     VARCHAR(120) NOT NULL,
    customer_id            INTEGER REFERENCES customer(customer_id),
    status                 VARCHAR(20) CHECK (status IN ('quoted','scheduled','delivered','invoiced','closed'))
);
