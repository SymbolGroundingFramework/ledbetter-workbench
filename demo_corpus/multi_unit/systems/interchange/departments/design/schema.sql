-- InterchangeWorks Design: local operational schema.
CREATE TABLE customer (
    customer_id   INTEGER PRIMARY KEY,
    business_name  VARCHAR(120) NOT NULL,
    segment       VARCHAR(40)
);

CREATE TABLE intersection_project (
    intersection_project_id INTEGER PRIMARY KEY,
    intersection_name    VARCHAR(120) NOT NULL,
    customer_id            INTEGER REFERENCES customer(customer_id),
    status                 VARCHAR(20)
);
