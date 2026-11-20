-- Boreworks Operations: local operational schema.
CREATE TABLE customer (
    customer_id   INTEGER PRIMARY KEY,
    client_name  VARCHAR(120) NOT NULL,
    segment       VARCHAR(40)
);

CREATE TABLE tunnel_project (
    tunnel_project_id INTEGER PRIMARY KEY,
    tunnel_name    VARCHAR(120) NOT NULL,
    customer_id            INTEGER REFERENCES customer(customer_id),
    status                 VARCHAR(20)
);
