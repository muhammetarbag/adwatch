# Design

<!-- impeccable:design-schema 1 -->

## World

A register panel from an instrument deck. The lineage is the lab deck on
arbag.dev: graphite navy, hairline panels, cyan as the live colour, monospace
micro-labels tracked wide, small radii, one status dot. What the labs do for a
simulated aircraft system, this does for a published airworthiness directive —
it puts a known value in front of the reader without decoration.

The register's own artifacts survive: `=` and `~` stay literal, dates stay
tabular, the caveat stays on screen. Nothing is a card; everything is a ruled row
in a panel.

## Themes

Dark is the deck, light is the same panel in daylight. Both are first-class and
both are measured. The theme follows `prefers-color-scheme` until the reader
toggles it, and the choice persists in `localStorage`.

## Color

| Token | Dark (deck) | Light (daylight) | Use |
| --- | --- | --- | --- |
| `--paper` | `#0B121D` | `#EEF3F7` | page ground |
| `--surface` | `#101C2A` | `#FFFFFF` | register, drawer |
| `--sunken` | `#0A1019` | `#E7EEF3` | rail, table header |
| `--raised` | `#142131` | `#F4F9FB` | inputs, pills, drawer head |
| `--ink` | `#E1E9F2` | `#0C1620` | primary text, 14.0:1 / 18.2:1 |
| `--ink-2` | `#B6C6D6` | `#33475A` | secondary text, 9.9:1 / 9.6:1 |
| `--ink-3` | `#8A9DB4` | `#4C6376` | labels and meta, 6.2–6.9:1 / 5.3–6.3:1 |
| `--rule` | `#26364A` | `#CBD8E2` | panel hairlines |
| `--rule-soft` | `#1C2B3D` | `#DEE7EE` | row rules |
| `--rule-strong` | `#33475D` | `#B6C6D2` | table head rule, hover borders |
| `--stamp` | `#65D9ED` | `#0B6E8A` | live colour: links, focus, selection |
| `--stamp-soft` | `#14303C` | `#D7EDF3` | selected row, pressed chip |
| `--ok` | `#83DAB5` | `#0B6B4F` | mirror dot |
| `--signal` | `#EEB96C` | `#8A5300` | effective within 30 days |
| `--alarm` | `#FB8691` | `#A61B2F` | reserved for superseded records |

Contrast figures are measured in the browser against the surface each token
actually sits on, both themes, every text role 4.5:1 or better. Accent is state,
never decoration: cyan means live or selected, amber means due, nothing glows for
its own sake.

## Type

System stacks only — the page ships inside the package and must render with the
network unplugged.

```
--sans: system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif
--mono: "JetBrains Mono", "JetBrainsMono Nerd Font", ui-monospace, SFMono-Regular, Menlo, Consolas, monospace
```

Mono carries everything structural: eyebrows, column heads, publication numbers,
class tags, dates, counts, the drawer's label column, document links. Sans is for
prose and subjects. Never mono for a sentence.

Scale, ratio ≈1.15, with tracking doing the work at the small end. Nothing
functional sits below 11px: `0.6875rem` eyebrows, drawer labels, class tags,
dates and buttons (+0.10–0.14em tracking), `0.75rem` numbers and controls,
`0.8125rem` body and table, `0.9375rem` wordmark and record title. The tracked
micro-label is the deck's voice; the letter size stays legible.

## Layout

- Header, 58px: wordmark with `// airworthiness register`, then the mirror as one
  pill — green dot, counts, sync date — and the theme toggle. A single lit
  segment of cyan under the wordmark, the rest of the hairline neutral.
- Filter rail, 268px: eyebrow label above each input, 34px inputs at 5px radius,
  class chips as pressed-toggle pills, the caveat pinned to the bottom.
- Register: sticky header on `--sunken`, 34px rows, hairline rules only, no zebra.
  The selected row is tinted `--stamp-soft` with a 2px cyan left edge.
- Drawer, 468px: a column of the shell, not an overlay, so the list stays
  readable. Its header sits on `--raised`; its body is a label/value table with
  hairline separators, like the lab's component inspector.
- Below 1180px the drawer becomes a panel that leaves the rail visible; below
  860px the rail collapses into a `FILTERS / SHOW` disclosure above the table and
  the record takes the whole screen as its own surface, never anchored under a
  header that may have wrapped to two rows. `Close` and `/` both return to the
  filters, because a full-screen record is exactly where a reader wonders how to
  search something else.

## Table

Columns: publication (mono, 140px), mark (`=` exact / `~` family, mono, cyan,
32px), class (mono pill, 58px), issued, effective, holder, subject. The class is
the only cell with a box around it. The urgency chip is a bordered amber capsule
in the effective column, and it only exists inside the 30-day window.

## States

Every control has default, hover, focus-visible, active and disabled; a disabled
`Exact type only` is visibly inert. Loading is six skeleton rows at 60% rule
opacity, never a centred spinner. Empty state teaches the query vocabulary with
three examples under a `START` eyebrow. Errors say what failed and what to do: a
stale mirror says `run adwatch update`.

## Record state

Three facts ride on the row without widening the table:

- a revision badge, `sup.rev` in `--stamp` at 9px, sits after the number
  (`2026-0144` + `R1`), because the mirror ships only the current revision and the
  number alone does not say one exists
- a publication that is not in force gets its class pill dashed and `--ink-3`, so
  `PAD` and `ADR` read as drafts rather than rules
- the drawer's state line (`#d-state`, mono, uppercase, `--signal`) says
  `not in force · revision 1 of 2026-0144 · superseded by …` in that order

Measured against their backgrounds: revision 5.21:1, state 5.67:1, summary
8.59:1. `#d-summary` holds the Federal Register abstract at 0.8125rem/1.55 in
`--ink-2`, capped at 9.5em with its own scroll, because an abstract is context
rather than the answer.

## Browser surfaces

Selection tinted from `--stamp` at 26%, `caret-color: var(--stamp)`,
`font-variant-numeric: tabular-nums` on every numeric column, themed thin
scrollbars, `focus-visible` 2px `--focus` at 1px offset, 999px radius only on
header pills.

## Motion

One authored transition: the drawer, 140ms, 6px slide. Row hover is a background
change at 90ms. No page-load choreography, no staggered reveals.
