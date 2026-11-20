// Torchlight Logistics part API.
// A "part" is a stocked item — the same kind of thing Meridian calls an "ingredient".
interface Part { part_id: number; part_name: string; unit_cost: number; }
export async function getPart(partId: number): Promise<Part> {
  // SELECT part_id, part_name, unit_cost FROM part WHERE part_id = ?
  return fetch(`/api/parts/${partId}`).then(r => r.json());
}
