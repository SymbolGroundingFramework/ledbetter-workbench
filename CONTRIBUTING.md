# Contributing

Thanks for looking. A few rules keep this project honest.

## The one rule

**Every claim cites its source.** If the tool says a concept means something, it
must point at a file, a line, and a quote. That discipline is the product; changes
that quietly drop provenance will not be merged.

## The four checks before a pull request

1. **Tests pass:** `python -m pytest tests -q` (438 tests at the time of writing).
2. **The slice is vertical:** code, tests, docs, and a live page if the UI changed.
3. **Defects fixed in the same change**, not deferred to a follow-up.
4. **Docs updated:** `CHANGELOG.md` and, if capability changed,
   `CAPABILITIES.md`.

## What is welcome

- Parsers for real formats we do not read yet (PDF text is in; OCR is out).
- Better extraction: stored procedures in more dialects, API specifications,
  dbt, BI definitions.
- Reasoning quality: taxonomy induction, concept typing, rule corroboration.
- UI/UX improvements that make the workbench easier to learn.
- Bug reports with a corpus or a failing test.

## What is deliberately out of scope

- **Entity resolution** on records (record linkage, a different discipline).
- A universal enterprise ontology, or automatic merging without a decision.
- Sending source files anywhere. The workbench is local-first, permanently.

## Style

- Python 3.12, standard library where possible.
- American English in docs and comments.
- Prose in the UI explains the *why*; a page should not require reading code.
- No marketing language. If a capability is partial, say so.

## Reporting issues

Include what you ran, what you expected, and what happened. If the bug is in
extraction, a minimal file that triggers it is worth more than a paragraph.
