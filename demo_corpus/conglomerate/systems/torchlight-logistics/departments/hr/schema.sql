-- torchlight-logistics Human Resources.
CREATE TABLE employee (
  employee_id INTEGER PRIMARY KEY,
  full_name TEXT NOT NULL,
  work_email TEXT UNIQUE,
  manager_id INTEGER REFERENCES employee(employee_id),
  status TEXT CHECK (status IN ('active','leave','terminated')),
  hire_dt TEXT NOT NULL
);
CREATE TABLE department (
  department_id INTEGER PRIMARY KEY,
  department_name TEXT NOT NULL,
  cost_center TEXT
);
CREATE TABLE assignment (
  employee_id INTEGER NOT NULL REFERENCES employee(employee_id),
  department_id INTEGER NOT NULL REFERENCES department(department_id),
  PRIMARY KEY (employee_id, department_id)
);
