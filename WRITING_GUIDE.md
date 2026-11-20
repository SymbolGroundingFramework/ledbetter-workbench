# Writing guide

Ledbetter product text uses **American English**. The rule is simple:

> Write American English unless you are quoting a customer, preserving a source
> identifier, or reproducing a term the customer owns.

## Spelling

Use the American form in product documentation, UI copy, code comments, commit
messages, and release notes.

| Use | Do not use |
|---|---|
| analyze, analyzed, analyzing | analyse, analysed, analysing |
| behavior | behaviour |
| canceled, canceling | cancelled, cancelling |
| catalog | catalogue |
| center | centre |
| color | colour |
| defense | defence |
| fulfill | fulfil |
| gray | grey |
| labeled, labeling | labelled, labelling |
| license (noun and verb) | licence |
| liter, meter | litre, metre |
| modeling, modeled | modelling, modelled |
| normalize, normalized | normalise, normalised |
| organize, organized | organise, organised |
| prioritize, prioritized | prioritise, prioritised |
| program | programme |
| recognize, recognized | recognise, recognised |
| signaling, signaled | signalling, signalled |
| traveled, traveling | travelled, travelling |
| utilize | utilise |

This applies to prose, not to code. Keep API names, table names, column names,
file names, and customer identifiers exactly as they are, even when they use
British spelling.

## Customer text

Never rewrite a customer’s words to fit the guide.

- Quotes stay verbatim, including spelling and punctuation.
- Source identifiers (`cust_nm`, `labelled_status`, `programme_code`) stay exact.
- A customer’s own term (`catalogue`, `licence`, `colour`) stays that term.
- If the product needs a normalized spelling, record it as an alias or note; do
  not silently replace the source.

## Voice

- Direct, evidence-first, present tense.
- Active voice unless the actor is unknown.
- Say what the software does, not what it “strives to empower.”
- Prefer a concrete noun to a metaphor.
- Avoid “leverage,” “seamless,” “robust,” “cutting-edge,” and “revolutionary.”
- No exclamation marks.

## Structure

- Headings in sentence case: “Sister systems,” not “Sister Systems.”
- One idea per paragraph; short paragraphs.
- Use tables for comparisons, numbered lists for sequences.
- Define an acronym on first use: “Web Ontology Language (OWL).”
- Put the verdict first, then the evidence, then the caveat.

## Product terms

Use these exact forms:

| Term | Meaning |
|---|---|
| **Ledbetter Workbench** | The product; “the Workbench” on later mention |
| **Ledbetter Studio** | The local web UI |
| **candidate** | A proposed type-layer row, not yet accepted |
| **register** | The candidate/evidence store |
| **standing** | candidate, corroborated, accepted, disputed, rejected, retired |
| **finding / ruling** | A review decision on a conflict |
| **gap** | A declared hole in coverage or extraction |
| **projection** | An export that declares its loss |
| **loss report** | The mandatory declaration of what a projection drops |
| **scope** | An organizational boundary: group, system, business unit, department |
| **system** | A namespaced source system or sister company |
| **domain** | A functional area such as Finance, HR, or CRM |
| **sister system** | A separately governed system/company mapped by proposal, not merged |
| **term link** | A proposal connecting a term to a dictionary entry |
| **ghost** | A term seen but not resolvable to a definition |
| **alias** | A spelling variant that points at a term, not a new concept |

Do not use “ontology” and “knowledge graph” interchangeably. The Workbench
produces an ontology/type graph; a knowledge graph needs instances.

## Dates, numbers, units

- Dates: ISO 8601, `2026-11-10`.
- Times: include the zone, `14:30 America/Chicago`.
- Thousands: `191,323`.
- Percent: `12%`, not `12 %`.
- Use the unit the customer uses; do not convert silently.

## UI copy

- Sentence case for labels and buttons: “Ingest & discover,” “Review queue.”
- Verbs for actions: “Save settings,” not “Settings save.”
- No periods on buttons or short labels.
- Error text says what happened and what to do next.
- A status must not rely on color alone.

## Check

Run:

```powershell
py -3.12 scripts\check_writing.py
```

It scans product-owned Markdown, Python, and HTML for common British forms. It
skips the corpus, vendored code, build output, and superseded drafts. It does not
rewrite anything; quoted customer text is reviewed by a person.
