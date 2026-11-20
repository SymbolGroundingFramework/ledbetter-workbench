-- Shared ERP core for a diversified civil contractor and materials producer.
-- Two reportable segments (Construction, Materials), many operating units,
-- one business-unit dimension. PostgreSQL dialect.

CREATE SCHEMA IF NOT EXISTS core;

-- business_unit: A reporting and operating entity with its own P&L.
CREATE TABLE core.business_unit (
    business_unit_id   SERIAL PRIMARY KEY,
    code               VARCHAR(20) NOT NULL UNIQUE, -- RIDGE, WATER, RIVERBEND, PACIFIC
    name               VARCHAR(150) NOT NULL,
    segment            VARCHAR(20) NOT NULL CHECK (segment IN ('Construction', 'Materials', 'Corporate', 'Specialty')),
    legal_entity_name  VARCHAR(200),
    region             VARCHAR(60),
    is_active          BOOLEAN NOT NULL DEFAULT TRUE,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- employee: A person employed by one operating unit.
CREATE TABLE core.employee (
    employee_id        SERIAL PRIMARY KEY,
    business_unit_id   INTEGER NOT NULL REFERENCES core.business_unit(business_unit_id),
    employee_number    VARCHAR(30) NOT NULL UNIQUE,
    first_name         VARCHAR(80) NOT NULL,
    last_name          VARCHAR(80) NOT NULL,
    job_title          VARCHAR(120),
    craft_code         VARCHAR(20), -- operator, laborer, engineer, superintendent
    hire_date          DATE,
    is_active          BOOLEAN NOT NULL DEFAULT TRUE
);

-- customer: A party that buys construction or materials.
CREATE TABLE core.customer (
    customer_id        SERIAL PRIMARY KEY,
    customer_number    VARCHAR(30) NOT NULL UNIQUE,
    name               VARCHAR(220) NOT NULL,
    customer_type      VARCHAR(30) NOT NULL CHECK (customer_type IN ('public_agency', 'private', 'federal', 'joint_venture')),
    primary_unit_id    INTEGER REFERENCES core.business_unit(business_unit_id),
    credit_hold        BOOLEAN NOT NULL DEFAULT FALSE,
    created_at         TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

-- vendor: A subcontractor, supplier, hauler, or testing lab.
CREATE TABLE core.vendor (
    vendor_id          SERIAL PRIMARY KEY,
    vendor_number      VARCHAR(30) NOT NULL UNIQUE,
    name               VARCHAR(220) NOT NULL,
    vendor_type        VARCHAR(30) NOT NULL CHECK (vendor_type IN ('subcontractor', 'supplier', 'hauler', 'testing_lab', 'professional_service')),
    is_qualified       BOOLEAN NOT NULL DEFAULT FALSE,
    insurance_expires  DATE
);

-- equipment: A owned or leased asset used on projects or at plants.
CREATE TABLE core.equipment (
    equipment_id       SERIAL PRIMARY KEY,
    business_unit_id   INTEGER NOT NULL REFERENCES core.business_unit(business_unit_id),
    asset_number       VARCHAR(40) NOT NULL UNIQUE,
    description        VARCHAR(200) NOT NULL,
    equipment_class    VARCHAR(30) NOT NULL CHECK (equipment_class IN ('tbm', 'paver', 'drill_rig', 'crane', 'haul_truck', 'plant', 'barge', 'support')),
    status             VARCHAR(20) NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'idle', 'repair', 'retired')),
    acquired_at        DATE
);
