-- RailWorks Maintenance: local operational schema.
CREATE TABLE customer (
    customer_id   INTEGER PRIMARY KEY,
    client_name  VARCHAR(120) NOT NULL,
    segment       VARCHAR(40)
);

CREATE TABLE track_segment (
    track_segment_id INTEGER PRIMARY KEY,
    segment_name    VARCHAR(120) NOT NULL,
    customer_id            INTEGER REFERENCES customer(customer_id),
    status                 VARCHAR(20)
);
