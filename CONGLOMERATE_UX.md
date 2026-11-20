# The conglomerate case: how the workbench should handle it

**Status:** design decision · **Date:** 2026-11-19

This answers: how should the UI/UX represent a conglomerate, should we build
unit ontologies before cross-company matching, and what *is* cross-company
matching. Written against the actual Helvica corpus, not in the abstract.

---

## What we actually have (grounding)

The Helvica tree, harvested:

```
Helvica Group          finance[Invoice, Payment]  hr[Employee, Department]
  ├─ Meridian Foods    + inventory[Ingredient, Warehouse, StockLevel]  + sales[Customer, SalesOrder]
  │    └─ Cressida Dairy  + inventory[Ingredient, Warehouse, StockLevel]
  └─ Torchlight Logistics + inventory[Part, Warehouse, StockLevel]     + sales[Customer, SalesOrder]
```

The current cross-unit pass produces 33 links like
`cressida-dairy.Invoice ↔ helvica-group.Invoice [definitionConflict]` and
`…Payment ↔ …Payment [closeMatch]`.

## The honest assessment of where we are

**We already build unit ontologies first.** That is correct and not accidental —
the harvest → domain → concept pipeline is per-unit by construction. Cross-unit
matching runs afterward. So the answer to "should we build the individual
ontologies first" is **yes, and we already do. The design is sound there.**

**What we call "cross-unit matching" today is label-and-definition matching on
classes.** It finds `Employee ↔ Employee` and `Invoice ↔ Invoice` across units.
That is real, but it is the *weakest* form of cross-company meaning. It misses
the two things that matter most:

1. **`Ingredient` ↔ `Part`.** Meridian/Cressida and Torchlight mean the same
   *kind* of thing — a stocked item — but use different words. Label matching
   will **never** find this. The group_rules.md even states it explicitly.
2. **The parent/child relationship.** Comparing `helvica-group.Employee` to
   `cressida-dairy.Employee` is a different question than comparing two siblings.
   A group standard vs. a local implementation. We compute the org relationship
   but the matching does not yet use it.

## What cross-company matching should actually be

Not one thing — **four distinct layers, in increasing order of meaning and
decreasing order of what we have:**

| Layer | What it is | Example | We have it? |
|---|---|---|---|
| **1. Entity/concept alignment** | same or similar *concept* across units | `Employee ↔ Employee`; `Ingredient ↔ Part` | label-matching only; **misses synonyms** |
| **2. Relationship alignment** | same *predicate* across units | both have `Employee reportsTo Manager` | partial (predicates are per-unit, not yet compared) |
| **3. Rule alignment** | same *business rule* across units | "stock level never negative" group-wide | not compared; rules are per-unit |
| **4. Instance matching** | same *individual* across units | "Acme Corp" is the same customer in two units' data | **out of scope — this is entity resolution, a different problem** |

**The key distinction:** layers 1–3 are about *meaning* (do these units define
the world the same way?). Layer 4 is about *identity* (are these two rows the
same real-world thing?). The videos and the user's own architecture both say
meaning is the ontology's job; identity resolution is a separate discipline
(record linkage / MDM). **Layer 4 is out of scope for the workbench, and should
stay out** — it is a different algorithm, different evidence, different risk.

## What the UI/UX should show

A conglomerate is not a flat list of companies — it is a **tree of scoped
ontologies plus an alignment layer.** The UI should make all three visible:

**1. The tree as the home view.** `/org` already renders the hierarchy. This is
the right mental model: Helvica Group at the top, units nested, each opening to
its own domains and ontology. A unit is *entered*, not just listed.

**2. A unit is a first-class ontology.** Clicking Meridian Foods shows *its*
concepts, predicates, rules, instances — the same screens as a single company,
scoped to that unit. This already mostly works via the `system` filter; it needs
to be the explicit frame, not a filter.

**3. The alignment layer as a separate, named view.** Cross-unit alignment is
*not* the unit ontology — it is a comparison *between* them. It deserves its own
presentation: pick a domain, see the concept across units side by side, with the
relationship (parent/child/sibling) framing the question. "Is Meridian's
Ingredient the same as Torchlight's Part?" is the question; the answer cites
both definitions and the group rule.

## The gaps, honestly

| Gap | Why it matters | Effort |
|---|---|---|
| **Synonym-aware concept alignment.** `Ingredient ↔ Part` is the real win and label-matching can't find it. Needs definition/structure/LLM comparison, not just names. | This is *the* conglomerate value. | M |
| **Relationship-aware matching.** Parent↔child is "standard vs. local"; sibling↔sibling is "peer divergence." The relationship should change the question and the verdict vocabulary. | Stops misreading intentional local difference as error. | S–M |
| **Rule comparison across units.** Group rules vs. unit rules: which hold, which diverge. | The governance question. | M |
| **Alignment as a stored, reviewable object.** Cross-unit links are computed; they should be proposals in the ontology registry with accept/reject, like everything else. | Consistency with the rest of the product. | S |
| **Instance matching** | Explicitly out of scope. | — |

## Recommendation

Do **layers 1–3 properly, in order, and declare layer 4 out of scope.**

1. **Make synonym-aware concept alignment work** (the Ingredient↔Part case):
   compare definitions + structure + a targeted LLM judgment, per domain, across
   units. This is the single most valuable conglomerate feature.
2. **Use the org relationship in the verdict.** A parent/child divergence is a
   candidate `conditional` or `narrower`; a sibling divergence is a candidate
   `closeMatch` or `definitionConflict`. Different questions, different labels.
3. **Compare rules across units** within a domain: group rule vs. unit rule —
   same, narrower, conflicting, or absent.
4. **Store cross-unit alignments as proposals** in the registry (review flow
   identical to term reconciliation), so they are governed, not just displayed.
5. **Declare instance matching out of scope** in the docs and the UI, so nobody
   expects record linkage from an ontology tool.

The UI: **tree → unit ontology → domain alignment view.** Three levels, each
honest about what it is.
