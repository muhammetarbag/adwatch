# Product

<!-- impeccable:product-schema 1 -->

## Platform

web

## Stack

Existing Python package, no runtime dependencies. The UI is served by the package
itself: `http.server` from the standard library plus one self-contained HTML
document with inline CSS and JS. No framework, no build step, no webfonts — the
whole point of the tool is that it runs on a hangar laptop with no network.

## Users

Part-66 mechanics and continuing-airworthiness (CAMO) engineers who have to state
which airworthiness directives apply to a specific aircraft type, and maintenance
planners who prepare work packages from that list. They know the domain vocabulary
(AD, EAD, PAD, effective date, approval holder) and do not need it explained. They
use a laptop on a desk, in an office or a hangar, usually with another system open
beside this one.

## Product Purpose

Answer "which directives apply to this type, and what must be done before this
date" without a browser tab per authority. One local mirror, one query, both EASA
and FAA, offline. Success is a correct shortlist in seconds and an obvious link to
the authoritative document for each row.

## Positioning

The only local, offline, queryable index of EASA and FAA airworthiness directives
that a mechanic can run from a terminal or from an agent over MCP. The authorities
publish documents and archives; neither publishes a machine-readable index with
date, holder and type filtering. adwatch is that index.

## Operating Context

- A query starts from a type designation (`A320-214`, `B737-800`, `TRENT 1000`) and
  usually narrows by effective date or approval holder.
- The answer is read, then the row is opened and its PDF consulted. The list is a
  pointer to approved data, never a substitute for it.
- The mirror is refreshed weekly; all queries are local and instant.
- The tool ships as a CLI first. The web surface is the same data for people who do
  not live in a terminal.

## Capabilities and Constraints

- Read-only. No accounts, no write path, no compliance records, no serial numbers.
- Model-level matching only: a hit means "this publication is written for your type",
  never "this aircraft conforms".
- Every row must carry its publication number, class, issue and effective date,
  holder and documents.
- The distinction between a type-specific hit and a family hit must stay visible,
  because it changes what the reader has to verify next.
- Data comes from the EASA archive export and the Federal Register API. Counts drift
  as the feeds grow; no number in the UI may be presented as fixed.
- Bind to loopback only. No telemetry, no external requests from the UI.

## Brand Commitments

Name: adwatch. Voice: technical, plain, no marketing. Lowercase product name,
sentence-case labels. The tool states its limits next to its answers rather than in
a footer.

## Evidence on Hand

- Live mirror at `~/.local/share/adwatch/adwatch.db`: 17,945 directives
  (EASA 17,454 / FAA 491), refreshed 2026-12-11.
- Real records usable as sample content, e.g. `2026-0203` (Rolls-Royce Trent 1000,
  effective 2026-11-10) and `AD2026-23-01` (Airbus A330, effective 2026-12-28).
- No testimonials, no customer logos, no benchmarks. Do not fabricate any.

## Product Principles

- The shortlist is the product; everything else is chrome around it.
- Show the reason for a hit (`=` direct, `~` family), never just the hit.
- Never imply compliance. The caveat travels with the results, not in a separate page.
- Speed is the feature: typing a type must never feel like a network call.

## Accessibility & Inclusion

Keyboard-complete: a query and a row can be reached, opened and closed without a
pointer. Text meets WCAG AA contrast in both themes; the table is a real table so
screen readers keep row and column relationships.
