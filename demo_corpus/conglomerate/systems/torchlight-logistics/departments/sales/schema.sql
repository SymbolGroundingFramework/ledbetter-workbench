-- torchlight-logistics Sales.
CREATE TABLE customer (
  customer_id INTEGER PRIMARY KEY,
  customer_name TEXT NOT NULL,
  email TEXT,
  status TEXT CHECK (status IN ('prospect','active','churned'))
);
CREATE TABLE sales_order (
  order_id INTEGER PRIMARY KEY,
  customer_id INTEGER NOT NULL REFERENCES customer(customer_id),
  order_dt TEXT NOT NULL,
  status TEXT CHECK (status IN ('new','confirmed','shipped','invoiced','cancelled'))
);
