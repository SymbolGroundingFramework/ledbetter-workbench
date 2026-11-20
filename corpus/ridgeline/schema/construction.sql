-- Construction segment: project-centric job cost, schedule, field execution.
CREATE SCHEMA IF NOT EXISTS construction;

-- project: A bounded construction engagement with a contract, budget, and schedule.
CREATE TABLE construction.project (
    project_id          SERIAL PRIMARY KEY,
    business_unit_id    INTEGER NOT NULL REFERENCES core.business_unit(business_unit_id),
    project_number      VARCHAR(30) NOT NULL UNIQUE,
    name                VARCHAR(250) NOT NULL,
    customer_id         INTEGER REFERENCES core.customer(customer_id),
    project_type        VARCHAR(30) NOT NULL CHECK (project_type IN ('highway', 'bridge', 'tunnel', 'federal', 'solar', 'rail', 'water', 'industrial')),
    status              VARCHAR(20) NOT NULL DEFAULT 'bid' CHECK (status IN ('bid', 'awarded', 'active', 'suspended', 'complete', 'closed')),
    contract_value      NUMERIC(18,2),
    start_date          DATE,
    planned_finish      DATE,
    location            VARCHAR(200),
    is_joint_venture    BOOLEAN NOT NULL DEFAULT FALSE,
    jv_percentage       NUMERIC(5,2)
);

-- contract: The prime agreement that governs a project's price and terms.
CREATE TABLE construction.contract (
    contract_id         SERIAL PRIMARY KEY,
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    contract_number     VARCHAR(50) NOT NULL,
    contract_type       VARCHAR(30) NOT NULL CHECK (contract_type IN ('lump_sum', 'unit_price', 'cm_gc', 'design_build', 'cost_plus')),
    original_amount     NUMERIC(18,2) NOT NULL,
    current_amount      NUMERIC(18,2),
    retainage_percent   NUMERIC(5,2) NOT NULL DEFAULT 5.00,
    execution_date      DATE
);

-- change_order: A contract modification that changes scope, price, or time.
CREATE TABLE construction.change_order (
    change_order_id     SERIAL PRIMARY KEY,
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    co_number           VARCHAR(20) NOT NULL,
    description         TEXT NOT NULL,
    amount              NUMERIC(18,2) NOT NULL,
    time_days           INTEGER DEFAULT 0,
    status              VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'rejected', 'void')),
    approved_date       DATE,
    UNIQUE (project_id, co_number)
);

-- cost_code: The lowest unit of budget and cost collection on a project.
CREATE TABLE construction.cost_code (
    cost_code_id        SERIAL PRIMARY KEY,
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    parent_cost_code_id INTEGER REFERENCES construction.cost_code(cost_code_id),
    code                VARCHAR(30) NOT NULL,
    description         VARCHAR(200),
    budget_amount       NUMERIC(18,2) NOT NULL DEFAULT 0,
    committed_amount    NUMERIC(18,2) NOT NULL DEFAULT 0,
    actual_cost         NUMERIC(18,2) NOT NULL DEFAULT 0,
    UNIQUE (project_id, code)
);

-- cost_transaction: One posted cost against a project and cost code.
CREATE TABLE construction.cost_transaction (
    transaction_id      BIGSERIAL PRIMARY KEY,
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    cost_code_id        INTEGER NOT NULL REFERENCES construction.cost_code(cost_code_id),
    vendor_id           INTEGER REFERENCES core.vendor(vendor_id),
    transaction_date    DATE NOT NULL,
    amount              NUMERIC(18,2) NOT NULL,
    cost_type           VARCHAR(20) NOT NULL CHECK (cost_type IN ('labor', 'material', 'equipment', 'subcontract', 'other')),
    source_document     VARCHAR(80)
);

-- progress_billing: A periodic owner billing with retainage withheld.
CREATE TABLE construction.progress_billing (
    billing_id          SERIAL PRIMARY KEY,
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    billing_number      INTEGER NOT NULL,
    period_end          DATE NOT NULL,
    work_completed      NUMERIC(18,2) NOT NULL,
    retainage_held      NUMERIC(18,2) NOT NULL,
    billed_amount       NUMERIC(18,2) NOT NULL,
    status              VARCHAR(20) NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'submitted', 'approved', 'paid')),
    UNIQUE (project_id, billing_number)
);

-- subcontract: A commitment to a subcontractor on a project.
CREATE TABLE construction.subcontract (
    subcontract_id      SERIAL PRIMARY KEY,
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    vendor_id           INTEGER NOT NULL REFERENCES core.vendor(vendor_id),
    scope               VARCHAR(250) NOT NULL,
    original_value      NUMERIC(18,2) NOT NULL,
    current_value       NUMERIC(18,2),
    retainage_percent   NUMERIC(5,2) DEFAULT 5.00,
    executed_at         DATE
);

-- project_vendor: A vendor approved to work for a project (association table).
CREATE TABLE construction.project_vendor (
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    vendor_id           INTEGER NOT NULL REFERENCES core.vendor(vendor_id),
    PRIMARY KEY (project_id, vendor_id)
);

-- schedule_activity: A planned or actual activity in the project schedule.
CREATE TABLE construction.schedule_activity (
    activity_id         BIGSERIAL PRIMARY KEY,
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    activity_code       VARCHAR(40) NOT NULL,
    name                VARCHAR(250) NOT NULL,
    predecessor_id      BIGINT REFERENCES construction.schedule_activity(activity_id),
    planned_start       DATE,
    planned_finish      DATE,
    actual_start        DATE,
    actual_finish       DATE,
    percent_complete    NUMERIC(5,2) NOT NULL DEFAULT 0,
    is_critical         BOOLEAN NOT NULL DEFAULT FALSE,
    UNIQUE (project_id, activity_code)
);

-- project_status_history: Every status transition for a project.
CREATE TABLE construction.project_status_history (
    history_id          BIGSERIAL PRIMARY KEY,
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    old_status          VARCHAR(20),
    new_status          VARCHAR(20) NOT NULL,
    changed_at          TIMESTAMPTZ NOT NULL,
    changed_by          INTEGER REFERENCES core.employee(employee_id),
    reason              TEXT
);

-- rfi: A request for information issued to the owner or engineer.
CREATE TABLE construction.rfi (
    rfi_id              SERIAL PRIMARY KEY,
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    rfi_number          VARCHAR(20) NOT NULL,
    subject             VARCHAR(250) NOT NULL,
    question            TEXT NOT NULL,
    answer              TEXT,
    status              VARCHAR(20) NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'answered', 'closed')),
    opened_at           DATE NOT NULL,
    answered_at         DATE,
    UNIQUE (project_id, rfi_number)
);

-- submittal: A shop drawing or product data submission requiring approval.
CREATE TABLE construction.submittal (
    submittal_id        SERIAL PRIMARY KEY,
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    submittal_number    VARCHAR(30) NOT NULL,
    title               VARCHAR(250) NOT NULL,
    specification_ref   VARCHAR(60),
    status              VARCHAR(20) NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'approved', 'approved_as_noted', 'rejected')),
    submitted_at        DATE,
    returned_at         DATE,
    UNIQUE (project_id, submittal_number)
);

-- risk_register: A project risk with owner, probability, and impact.
CREATE TABLE construction.risk_register (
    risk_id             SERIAL PRIMARY KEY,
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    risk_code           VARCHAR(20) NOT NULL,
    description         TEXT NOT NULL,
    category            VARCHAR(30) CHECK (category IN ('cost', 'schedule', 'safety', 'quality', 'environmental', 'commercial')),
    probability         VARCHAR(10) CHECK (probability IN ('low', 'medium', 'high')),
    impact              VARCHAR(10) CHECK (impact IN ('low', 'medium', 'high')),
    owner_employee_id   INTEGER REFERENCES core.employee(employee_id),
    status              VARCHAR(20) DEFAULT 'open' CHECK (status IN ('open', 'mitigated', 'realized', 'closed')),
    UNIQUE (project_id, risk_code)
);

-- lesson_learned: A retrospective observation tied to a project.
CREATE TABLE construction.lesson_learned (
    lesson_id           SERIAL PRIMARY KEY,
    project_id          INTEGER REFERENCES construction.project(project_id),
    category            VARCHAR(30) NOT NULL CHECK (category IN ('estimating', 'scheduling', 'field', 'procurement', 'safety', 'quality', 'commercial')),
    observation         TEXT NOT NULL,
    recommendation      TEXT,
    captured_at         DATE NOT NULL,
    captured_by         INTEGER REFERENCES core.employee(employee_id)
);

-- daily_report: One day of field execution on a project.
CREATE TABLE construction.daily_report (
    report_id           BIGSERIAL PRIMARY KEY,
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    report_date         DATE NOT NULL,
    superintendent_id   INTEGER REFERENCES core.employee(employee_id),
    weather             VARCHAR(40),
    crew_hours          NUMERIC(10,2),
    work_performed      TEXT,
    safety_incidents    INTEGER NOT NULL DEFAULT 0,
    UNIQUE (project_id, report_date)
);

-- equipment_utilization: Equipment hours charged to a project on a date.
CREATE TABLE construction.equipment_utilization (
    utilization_id      BIGSERIAL PRIMARY KEY,
    equipment_id        INTEGER NOT NULL REFERENCES core.equipment(equipment_id),
    project_id          INTEGER NOT NULL REFERENCES construction.project(project_id),
    usage_date          DATE NOT NULL,
    hours               NUMERIC(6,2) NOT NULL,
    idle_hours          NUMERIC(6,2) NOT NULL DEFAULT 0,
    operator_id         INTEGER REFERENCES core.employee(employee_id)
);
