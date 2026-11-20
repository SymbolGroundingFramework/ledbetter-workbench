// Order API: reads orders and their customers.
interface Customer { customer_id: number; customer_name: string; email: string; }
interface Order { order_id: number; customer_id: number; status_cd: string; }

// A customer may place many orders; each order belongs to exactly one customer.
export async function getCustomerOrders(customerId: number): Promise<Order[]> {
  // SELECT order_id, customer_id, status_cd FROM orders WHERE customer_id = ?
  return fetch(`/api/customers/${customerId}/orders`).then(r => r.json());
}

// An order must reference an existing customer.
export async function placeOrder(order: Order): Promise<void> {
  if (!order.customer_id) throw new Error("order requires a customer");
  await fetch(`/api/orders`, { method: "POST", body: JSON.stringify(order) });
}
