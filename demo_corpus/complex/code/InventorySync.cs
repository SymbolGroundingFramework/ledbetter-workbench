namespace Atlas.Warehouse;

/// <summary>
/// Inventory synchronization (excerpt).
/// Inventory is the quantity of a product on hand at a warehouse.
/// </summary>
public sealed class InventorySync
{
    public void ApplyCount(long warehouseId, long productId, decimal qtyOnHand)
    {
        if (qtyOnHand < 0) throw new ArgumentOutOfRangeException(nameof(qtyOnHand));
        // warehouse_id + product_id are the natural key in the warehouse system.
    }
}
