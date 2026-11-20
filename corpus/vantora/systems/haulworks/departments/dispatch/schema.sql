-- HaulWorks Dispatch: local operational schema.
CREATE TABLE customer (
    customer_id   INTEGER PRIMARY KEY,
    shipper_name  VARCHAR(120) NOT NULL,
    segment       VARCHAR(40)
);

CREATE TABLE load (
    load_id INTEGER PRIMARY KEY,
    load_name    VARCHAR(120) NOT NULL,
    customer_id            INTEGER REFERENCES customer(customer_id),
    status                 VARCHAR(20)
);
