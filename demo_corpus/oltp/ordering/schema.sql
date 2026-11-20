-- Ordering system (OLTP).
CREATE TABLE customers (
  customer_id INTEGER PRIMARY KEY,
  customer_name TEXT NOT NULL,
  email TEXT,
  segment TEXT CHECK (segment IN ('prospect','active','churned')),
  created_dt TEXT
);
CREATE TABLE products (
  product_id INTEGER PRIMARY KEY,
  product_name TEXT NOT NULL,
  unit_price REAL CHECK (unit_price >= 0)
);
CREATE TABLE orders (
  order_id INTEGER PRIMARY KEY,
  customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
  order_dt TEXT,
  status_cd TEXT CHECK (status_cd IN ('new','confirmed','invoiced','shipped','cancelled')),
  invoice_settled INTEGER NOT NULL DEFAULT 0
);
CREATE TABLE order_lines (
  order_id INTEGER NOT NULL REFERENCES orders(order_id),
  line_number INTEGER NOT NULL,
  product_id INTEGER NOT NULL REFERENCES products(product_id),
  quantity INTEGER CHECK (quantity > 0),
  PRIMARY KEY (order_id, line_number)
);
