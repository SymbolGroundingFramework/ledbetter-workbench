-- Operations domain tables.
CREATE TABLE operations_terminal_visit (
    visit_id      INTEGER PRIMARY KEY,
    terminal_code VARCHAR(8) NOT NULL,
    gate_in_at    TIMESTAMP NOT NULL,
    gate_out_at   TIMESTAMP
);
