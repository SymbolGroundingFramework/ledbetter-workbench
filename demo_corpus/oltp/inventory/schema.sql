-- Inventory system (OLTP).
CREATE TABLE suppliers (
  supplier_id INTEGER PRIMARY KEY,
  supplier_name TEXT NOT NULL,
  email TEXT
);
CREATE TABLE parts (
  part_id INTEGER PRIMARY KEY,
  part_name TEXT NOT NULL,
  supplier_id INTEGER NOT NULL REFERENCES suppliers(supplier_id)
);
CREATE TABLE stock_levels (
  part_id INTEGER NOT NULL REFERENCES parts(part_id),
  warehouse TEXT NOT NULL,
  quantity INTEGER CHECK (quantity >= 0),
  PRIMARY KEY (part_id, warehouse)
);
