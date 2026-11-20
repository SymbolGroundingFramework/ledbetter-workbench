// Meridian Foods inventory rules.
// A stock level may never be negative in any warehouse.
public void AdjustStock(int ingredientId, int warehouseId, int delta) {
    if (Current(ingredientId, warehouseId) + delta < 0)
        throw new InvalidOperationException("stock level cannot go negative");
    // UPDATE stock_level SET qty = qty + @delta WHERE ingredient_id = @ingredientId
}
