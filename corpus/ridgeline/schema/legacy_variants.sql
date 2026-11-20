-- Acquisition-era and legacy extracts. Deliberately inconsistent names:
-- cust_nm, custid, customer_name; invoicedt, inv_dt; job_no, contract_amt;
-- cc_cd, qty, amt. These coexist with the canonical schema and are not renamed.

CREATE SCHEMA IF NOT EXISTS core;

-- customer_legacy: The customer master from the pre-ERP billing system.
CREATE TABLE core.customer_legacy (
    custid          INTEGER PRIMARY KEY,
    cust_nm         VARCHAR(200),
    customer        VARCHAR(200),
    customer_name   VARCHAR(200),
    cust_key        VARCHAR(30),
    cust_typ        VARCHAR(30),
    load_dt         DATE
);

-- vendor_master: Vendor master from the acquired Mississippi business.
CREATE TABLE core.vendor_master (
    vend_no         INTEGER PRIMARY KEY,
    vend_nm         VARCHAR(220),
    vend_typ        VARCHAR(30),
    ins_exp_dt      DATE
);

-- equip_mstr: Equipment master from the legacy plant system.
CREATE TABLE core.equip_mstr (
    equip_no        INTEGER PRIMARY KEY,
    equip_desc      VARCHAR(200),
    equip_typ       VARCHAR(30),
    bu_cd           VARCHAR(20)
);

CREATE SCHEMA IF NOT EXISTS construction;

-- job_master: The legacy job master; "job" is the old word for project.
CREATE TABLE construction.job_master (
    job_no          VARCHAR(30) PRIMARY KEY,
    job_nm          VARCHAR(250),
    custid          INTEGER,
    contract_amt    NUMERIC(18,2),
    start_dt        DATE,
    end_dt          DATE,
    job_stat        VARCHAR(20)
);

-- job_cost_code: Legacy cost codes keyed by job number and cost code.
CREATE TABLE construction.job_cost_code (
    job_no          VARCHAR(30) NOT NULL,
    cc_cd           VARCHAR(30) NOT NULL,
    cc_desc         VARCHAR(200),
    budget_amt      NUMERIC(18,2),
    commit_amt      NUMERIC(18,2),
    actual_amt      NUMERIC(18,2),
    PRIMARY KEY (job_no, cc_cd)
);

-- co_log: Change orders in the legacy job-cost system.
CREATE TABLE construction.co_log (
    co_no           VARCHAR(20) PRIMARY KEY,
    job_no          VARCHAR(30),
    co_desc         TEXT,
    co_amt          NUMERIC(18,2),
    co_dt           DATE,
    co_stat         VARCHAR(20)
);

CREATE SCHEMA IF NOT EXISTS materials;

-- invoice_hdr: Legacy billing header, with three spellings of customer name.
CREATE TABLE materials.invoice_hdr (
    inv_no          VARCHAR(30) PRIMARY KEY,
    custid          INTEGER,
    cust_nm         VARCHAR(200),
    customer_name   VARCHAR(200),
    invoicedt       DATE,
    inv_dt          DATE,
    tot_amt         NUMERIC(18,2),
    tax_amt         NUMERIC(18,2),
    inv_stat        VARCHAR(20)
);

-- invoice_line: Legacy invoice detail with abbreviated quantities and amount.
CREATE TABLE materials.invoice_line (
    inv_no          VARCHAR(30) NOT NULL,
    line_no         INTEGER NOT NULL,
    prod_cd         VARCHAR(30),
    qty             NUMERIC(14,2),
    unit_price      NUMERIC(12,4),
    ext_amt         NUMERIC(18,2),
    PRIMARY KEY (inv_no, line_no)
);

CREATE SCHEMA IF NOT EXISTS specialty;

-- well_master: Ridgeline Water legacy well inventory.
CREATE TABLE specialty.well_master (
    well_no         VARCHAR(50) PRIMARY KEY,
    well_typ        VARCHAR(30),
    depth_ft        NUMERIC(8,1),
    capacity_mgd    NUMERIC(8,2),
    well_stat       VARCHAR(20)
);
