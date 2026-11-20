-- InterchangeWorks IT: integration-owned schema.
CREATE TABLE customer (
    customer_id   INTEGER PRIMARY KEY,
    business_name  VARCHAR(120) NOT NULL,
    status        VARCHAR(20) NOT NULL
);

CREATE TABLE integration_job (
    job_id        INTEGER PRIMARY KEY,
    job_name      VARCHAR(120) NOT NULL,
    customer_id   INTEGER REFERENCES customer(customer_id),
    schedule      VARCHAR(40)
);
