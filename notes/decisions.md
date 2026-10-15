# Decisions

Each entry records a choice, why I made it, and what I rejected.

## D1-001: Where the `checkpoints` volume lives
**Date:** 2026-10-15

**Decision:** The `checkpoints` volume is in `dld.raw`, next to `landing`.

**Why:**
- Checkpoints only track the Auto Loader streams that fill raw tables, so they belong with those tables.
- If I rebuild `raw`, the checkpoints go with it. A leftover checkpoint in another schema could make Auto Loader skip files it has never loaded into the new tables.
- One schema means one set of permissions for loading.

**Rejected:**
- `dld.meta`: it keeps all bookkeeping together, but it separates the checkpoint from the tables it protects, and the stale-checkpoint risk above.
- `dld.core`: that schema is for finished facts and dimensions, not ingestion files.

**Consequence:** The volume's path is permanent once data is in it. Moving it later means recreating it and changing every path that points to it.

## D1-002: Where the `landing` volume lives
**Date:** 2026-10-15

**Decision:** `landing` is in `dld.raw`, at `/Volumes/dld/raw/landing/`.

**Why:** It holds the original files unchanged, and the brief uses this path.

**Rejected:** None. The brief fixed this one.

## D1-003: Setup SQL lives in files, not UI clicks
**Date:** 2026-10-15

**Decision:** The catalog, schemas and volumes are created by `sql/ddl/001_schemas.sql`, with `IF NOT EXISTS` on every statement.

**Why:** The file can be re-run safely, is tracked in Git, and the migration ledger can hash it. A migration is never edited after it runs, so changes go in a new file.

**Rejected:** Creating objects through the Catalog UI. It leaves no record and can't be repeated.

## D1-004: Display grains for the mart
**Date:** 2026-10-15

**Decision:** The main display grain is **area x month x property type**.
One row in the monthly price table = one property type, in one area,
in one calendar month.

A second grain, **all of Dubai x month x property type**, gives a
market-wide line to compare each area against.

**Business question this answers:**
How has the market price of each property type moved over time in
each area of Dubai, and how does each area compare with the whole market?

**Why:**
- It matches the question I want the dashboard to answer: price trends
  by property type in different places, for investment-style analysis.
- Property types are never blended in the mart, so property type has to
  be part of the grain.
- Medians can't be added up or averaged to a bigger grain. Each
  grain I display gets its own median, computed from the individual
  sale rows. The Dubai-wide median is NOT the average of area medians.
- Month is detailed enough to show trends without making each group
  too small.

**Rejected:**
- Project x month x property type: more detail, but many groups would
  have only a few sales, so the medians would be noisy. Can be added later.
- Building-level grain: same problem, even smaller groups.
- Year or quarter: hides the short-term trend I want to see.
- Day or week: too few sales per group, and DLD dates are processing
  stamps on weekdays only.
- Averaging monthly medians to get a yearly figure: mathematically wrong.

**Consequence:**
- The mart tables (for example `price_monthly`) and the percentile
  tables are built at this grain, and the dashboard reads only those.
- A new grain later means a new table, built from the sale rows,
  and not a roll-up of this one.
- Check sample sizes once real data is loaded. If many groups
  have very few sales, note it as a known limit.