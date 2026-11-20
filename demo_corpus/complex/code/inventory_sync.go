// Inventory sync: keeps stock levels non-negative.
package main

// A stock level may never be negative in any warehouse.
func AdjustStock(partID int, warehouse string, delta int) error {
    if current(partID, warehouse)+delta < 0 {
        return errors.New("stock level cannot go negative")
    }
    // UPDATE stock_levels SET qty = qty + ? WHERE part_id = ? AND warehouse = ?
    return nil
}
