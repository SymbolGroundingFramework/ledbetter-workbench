-- T-SQL: settle an invoice once payment clears.
CREATE PROCEDURE usp_SettleInvoice
  @invoice_id INT,
  @amount MONEY
AS
BEGIN
  IF @amount <= 0
    THROW 50001, 'amount must be positive', 1;
  UPDATE invoice SET status = 'paid' WHERE invoice_id = @invoice_id;
  INSERT INTO payment (invoice_id, amount, paid_dt)
    SELECT @invoice_id, @amount, GETDATE() FROM invoice WHERE invoice_id = @invoice_id;
END
GO
