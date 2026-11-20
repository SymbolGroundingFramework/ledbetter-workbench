-- cressida-dairy Inventory.
CREATE TABLE ingredient (
  ingredient_id INTEGER PRIMARY KEY,
  ingredient_name TEXT NOT NULL,
  unit_cost REAL CHECK (unit_cost >= 0)
);
CREATE TABLE warehouse (
  warehouse_id INTEGER PRIMARY KEY,
  warehouse_name TEXT NOT NULL
);
CREATE TABLE stock_level (
  ingredient_id INTEGER NOT NULL REFERENCES ingredient(ingredient_id),
  warehouse_id INTEGER NOT NULL REFERENCES warehouse(warehouse_id),
  qty INTEGER CHECK (qty >= 0),
  PRIMARY KEY (ingredient_id, warehouse_id)
);
