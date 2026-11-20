# Vantora Infrastructure Group corpus

Six sister units, each with an IT department and a local operations department.
Every department has its own schema and definitions. Customer, project, and cost
code deliberately conflict across scopes, including inside one unit.

| Unit | Domain | Departments |
|---|---|---|
| Boreworks | Tunnels | it, operations |
| RailWorks | Rail | it, maintenance |
| HighwayWorks | Highways | it, estimating |
| InterchangeWorks | Intersections | it, design |
| SpanWorks | Bridges | it, inspection |
| HaulWorks | Logistics | it, dispatch |

Run:

```powershell
lb ingest corpus/vantora
lb discover --out out/vantora
lb systems --out out/vantora
```

Expected: 12 department scopes, 24 tables, and cross-scope Customer links that
remain proposals, not merges.
