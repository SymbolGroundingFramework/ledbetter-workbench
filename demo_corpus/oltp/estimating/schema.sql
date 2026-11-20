-- Cost-estimation system (OLTP).
CREATE TABLE projects (
  project_id INTEGER PRIMARY KEY,
  project_name TEXT NOT NULL,
  start_dt TEXT
);
CREATE TABLE rate_cards (
  rate_id INTEGER PRIMARY KEY,
  part_name TEXT NOT NULL,
  hourly_rate REAL CHECK (hourly_rate >= 0)
);
CREATE TABLE estimates (
  estimate_id INTEGER PRIMARY KEY,
  project_id INTEGER NOT NULL REFERENCES projects(project_id),
  estimate_dt TEXT,
  status_cd TEXT CHECK (status_cd IN ('draft','submitted','approved','rejected'))
);
CREATE TABLE estimate_lines (
  estimate_id INTEGER NOT NULL REFERENCES estimates(estimate_id),
  line_number INTEGER NOT NULL,
  part_id INTEGER NOT NULL,
  hours INTEGER CHECK (hours > 0),
  PRIMARY KEY (estimate_id, line_number)
);
