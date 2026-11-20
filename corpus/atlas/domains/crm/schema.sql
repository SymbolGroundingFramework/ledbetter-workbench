-- CRM system: customer, contact, lead, opportunity.
CREATE SCHEMA IF NOT EXISTS crm;

-- customer: A party that buys Atlas products or services.
CREATE TABLE crm.customer (
    cust_id          INTEGER PRIMARY KEY,
    cust_nm          VARCHAR(200) NOT NULL,
    cust_type        VARCHAR(20) NOT NULL CHECK (cust_type IN ('prospect', 'active', 'churned')),
    email            VARCHAR(200),
    phone            VARCHAR(30),
    business_unit_id INTEGER REFERENCES core.business_unit(business_unit_id),
    created_dt       DATE,
    credit_hold      BOOLEAN NOT NULL DEFAULT FALSE
);

-- contact: A person at a customer account.
CREATE TABLE crm.contact (
    contact_id       INTEGER PRIMARY KEY,
    cust_id          INTEGER NOT NULL REFERENCES crm.customer(cust_id),
    first_name       VARCHAR(80),
    last_name        VARCHAR(80),
    email            VARCHAR(200),
    phone            VARCHAR(30),
    role_title       VARCHAR(120)
);

-- lead: An unqualified prospect before conversion.
CREATE TABLE crm.lead (
    lead_id          INTEGER PRIMARY KEY,
    company_nm       VARCHAR(200),
    contact_nm       VARCHAR(160),
    email            VARCHAR(200),
    source_cd        VARCHAR(30),
    status_cd        VARCHAR(20) CHECK (status_cd IN ('new', 'working', 'qualified', 'converted', 'dead')),
    created_dt       DATE
);

-- opportunity: A potential sale tied to a customer and a campaign.
CREATE TABLE crm.opportunity (
    opp_id           INTEGER PRIMARY KEY,
    cust_id          INTEGER REFERENCES crm.customer(cust_id),
    campaign_id      INTEGER,
    opp_name         VARCHAR(200) NOT NULL,
    stage_cd         VARCHAR(20) CHECK (stage_cd IN ('qualify', 'propose', 'negotiate', 'won', 'lost')),
    amount           NUMERIC(14,2),
    close_dt         DATE
);
