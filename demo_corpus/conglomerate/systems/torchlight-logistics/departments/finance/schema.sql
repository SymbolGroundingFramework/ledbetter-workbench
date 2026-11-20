-- torchlight-logistics Finance.
CREATE TABLE invoice (
  invoice_id INTEGER PRIMARY KEY,
  customer_ref TEXT NOT NULL,
  invoice_dt TEXT NOT NULL,
  amount REAL CHECK (amount >= 0),
  status TEXT CHECK (status IN ('draft','sent','paid','void'))
);
CREATE TABLE payment (
  payment_id INTEGER PRIMARY KEY,
  invoice_id INTEGER NOT NULL REFERENCES invoice(invoice_id),
  paid_dt TEXT NOT NULL,
  amount REAL CHECK (amount > 0)
);
