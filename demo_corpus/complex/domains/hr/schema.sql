-- Human resources: departments, positions, employees, payroll, time off.
CREATE SCHEMA IF NOT EXISTS hr;

-- department: An organizational department within a business unit.
CREATE TABLE hr.department (
    dept_id          INTEGER PRIMARY KEY,
    dept_nm          VARCHAR(120) NOT NULL,
    business_unit_id INTEGER NOT NULL,
    cost_center_id   INTEGER,
    manager_id       INTEGER
);

-- position: A job title and grade.
CREATE TABLE hr.position (
    position_id      INTEGER PRIMARY KEY,
    position_nm      VARCHAR(120) NOT NULL,
    job_family       VARCHAR(40) CHECK (job_family IN ('engineering', 'sales', 'operations', 'finance', 'hr', 'it', 'marketing')),
    grade_cd         VARCHAR(10)
);

-- employee: A person employed by Calhoun Industrial Group.
CREATE TABLE hr.employee (
    emp_id           INTEGER PRIMARY KEY,
    emp_nm           VARCHAR(160) NOT NULL,
    dept_id          INTEGER REFERENCES hr.department(dept_id),
    position_id      INTEGER REFERENCES hr.position(position_id),
    business_unit_id INTEGER,
    hire_dt          DATE,
    termination_dt   DATE,
    salary_amt       NUMERIC(12,2),
    manager_id       INTEGER
);

-- payroll_run: One payroll period for one employee.
CREATE TABLE hr.payroll_run (
    payroll_id       INTEGER PRIMARY KEY,
    emp_id           INTEGER NOT NULL REFERENCES hr.employee(emp_id),
    pay_period_end   DATE NOT NULL,
    gross_amt        NUMERIC(12,2) NOT NULL,
    tax_amt          NUMERIC(12,2) NOT NULL,
    net_amt          NUMERIC(12,2) NOT NULL
);

-- time_off: One approved leave request.
CREATE TABLE hr.time_off (
    time_off_id      INTEGER PRIMARY KEY,
    emp_id           INTEGER NOT NULL REFERENCES hr.employee(emp_id),
    leave_type       VARCHAR(20) CHECK (leave_type IN ('vacation', 'sick', 'parental', 'bereavement')),
    start_dt         DATE NOT NULL,
    end_dt           DATE NOT NULL,
    hours            NUMERIC(6,2) NOT NULL,
    approved         BOOLEAN NOT NULL DEFAULT FALSE
);
