-- Federal contracting extensions: FAR clauses, bonding, wage determinations.
CREATE SCHEMA IF NOT EXISTS federal;

-- federal_contract: A federal award linked to a construction project.
CREATE TABLE federal.federal_contract (
    federal_contract_id BIGSERIAL PRIMARY KEY,
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    agency              VARCHAR(120) NOT NULL,
    contract_number     VARCHAR(60) NOT NULL UNIQUE,
    naics_code          VARCHAR(10),
    set_aside          VARCHAR(30) CHECK (set_aside IN ('none', 'small_business', 'sdvosb', 'hubzone', '8a')),
    awarded_at          DATE,
    period_of_performance_end DATE
);

-- contract_clause: A FAR or agency clause incorporated into an award.
CREATE TABLE federal.contract_clause (
    clause_id           BIGSERIAL PRIMARY KEY,
    federal_contract_id BIGINT NOT NULL REFERENCES federal.federal_contract(federal_contract_id),
    far_clause          VARCHAR(30) NOT NULL,
    title               VARCHAR(200),
    flowdown_required   BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (federal_contract_id, far_clause)
);

-- bonding: A payment, performance, or bid bond on a federal award.
CREATE TABLE federal.bonding (
    bond_id             BIGSERIAL PRIMARY KEY,
    federal_contract_id BIGINT NOT NULL REFERENCES federal.federal_contract(federal_contract_id),
    bond_type           VARCHAR(20) NOT NULL CHECK (bond_type IN ('bid', 'performance', 'payment')),
    bond_amount         NUMERIC(18,2) NOT NULL,
    surety_name         VARCHAR(200),
    effective_date      DATE,
    expires_date        DATE
);
