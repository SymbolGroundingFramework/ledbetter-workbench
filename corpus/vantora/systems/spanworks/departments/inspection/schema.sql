-- SpanWorks Inspection: local operational schema.
CREATE TABLE customer (
    customer_id   INTEGER PRIMARY KEY,
    account_name  VARCHAR(120) NOT NULL,
    segment       VARCHAR(40)
);

CREATE TABLE bridge_asset (
    bridge_asset_id INTEGER PRIMARY KEY,
    bridge_name    VARCHAR(120) NOT NULL,
    customer_id            INTEGER REFERENCES customer(customer_id),
    status                 VARCHAR(20)
);
