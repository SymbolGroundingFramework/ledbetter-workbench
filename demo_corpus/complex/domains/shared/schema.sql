-- Calhoun Industrial Group shared core.
CREATE SCHEMA IF NOT EXISTS core;

-- business_unit: A reporting and operating unit of Calhoun Industrial Group.
CREATE TABLE core.business_unit (
    business_unit_id   INTEGER PRIMARY KEY,
    unit_code          VARCHAR(20) NOT NULL UNIQUE,
    unit_name          VARCHAR(120) NOT NULL,
    segment            VARCHAR(30) NOT NULL CHECK (segment IN ('Manufacturing', 'Retail', 'Services', 'Logistics', 'Energy', 'Digital')),
    region             VARCHAR(40),
    is_active          BOOLEAN NOT NULL DEFAULT TRUE
);
