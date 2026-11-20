-- torchlight-logistics Inventory.
CREATE TABLE part (
  part_id INTEGER PRIMARY KEY,
  part_name TEXT NOT NULL,
  unit_cost REAL CHECK (unit_cost >= 0)
);
CREATE TABLE warehouse (
  warehouse_id INTEGER PRIMARY KEY,
  warehouse_name TEXT NOT NULL
);
CREATE TABLE stock_level (
  part_id INTEGER NOT NULL REFERENCES part(part_id),
  warehouse_id INTEGER NOT NULL REFERENCES warehouse(warehouse_id),
  qty INTEGER CHECK (qty >= 0),
  PRIMARY KEY (part_id, warehouse_id)
);
