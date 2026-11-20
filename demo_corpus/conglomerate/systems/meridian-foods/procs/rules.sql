-- Meridian Foods: receive stock, never below zero.
CREATE PROCEDURE usp_AdjustStock @ingredient_id INT, @warehouse_id INT, @delta INT AS
BEGIN
  IF (SELECT qty FROM stock_level WHERE ingredient_id = @ingredient_id AND warehouse_id = @warehouse_id) + @delta < 0
    THROW 50011, 'stock level cannot go negative', 1;
  UPDATE stock_level SET qty = qty + @delta WHERE ingredient_id = @ingredient_id AND warehouse_id = @warehouse_id;
END
