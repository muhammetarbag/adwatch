# Design

<!-- impeccable:design-schema 1 -->

## World

An airworthiness register, not a dashboard. The reference artifacts are the ones
already on a mechanic's desk: the stamped AD printout, the engineering drawing's
title block, the inspection card. Hairline rules, monospace where the value is an
identifier or a date, tabular numerals, dense rows, no cards. Color is ink plus one
stamp, and the only saturated mark in the interface is urgency.

## Themes

Light is paper stock; dark is the same register after hours. Both are first-class.
The theme follows `prefers-color-scheme` until the reader toggles it, and the choice
persists in `localStorage`.

## Color

| Token | Light | Dark | Use |
| --- | --- | --- | --- |
| `--paper` | `#FBF9F5` | `#131517` | page ground |
| `--surface` | `#FFFFFF` | `#191C1E` | rail, table, drawer |
| `--sunken` | `#F4F1EA` | `#101214` | table header, inputs |
| `--ink` | `#17191B` | `#E9E6DE` | primary text |
| `--ink-2` | `#575A57` | `#A5A29A` | secondary text (AA on surface) |
| `--ink-3` | `#5F625F` | `#98958D` | labels and meta; 5.5:1 on sunken, 6.2:1 on surface |
| `--rule` | `#DCD7CC` | `#2C3033` | hairlines |
| `--rule-strong` | `#B9B3A6` | `#454A4E` | table header rule, input borders |
| `--stamp` | `#1F5C57` | `#59B3AC` | links, focus, primary action |
| `--signal` | `#8F4A0C` | `#D8913F` | due within 30 days |
| `--signal-bg` | `#F6E9DA` | `#2A2113` | signal chip ground |

Accent is state, never decoration. No gradient text, no glass, no second accent.

## Type

One sans family, one mono family, both system stacks — the tool must run offline
with no webfont fetch.

```
--sans: ui-sans-serif, system-ui, -apple-system, "Segoe UI", Roboto, "Helvetica Neue", Arial, sans-serif
--mono: ui-monospace, "SF Mono", "JetBrains Mono", "Cascadia Mono", "Roboto Mono", Menlo, Consolas, monospace
```

Fixed rem scale, ratio ≈1.15: `0.6875rem` labels (uppercase, +0.04em tracking),
`0.75rem` meta, `0.8125rem` table and controls, `0.875rem` body, `1rem` section,
`1.25rem` page title. Mono applies to publication numbers, type designations,
dates and counts. Never mono for prose.

## Layout

- A title-block header, 56px: wordmark, mirror counts, sync time, theme toggle.
- A 260px filter rail, sticky, hairline right edge. Inputs are 32px, 3px radius.
- The register fills the rest: sticky table header, 30px rows, no zebra — hairline
  rows only, so the eye follows columns.
- The detail drawer is 460px wide, opens over the register from the right with a
  single 180ms slide of 8px plus fade. Below 1060px it becomes a full-width panel.
- Below 860px the rail collapses into a disclosure above the table.

## Table

Columns: publication number (mono, 12ch), mark (`=` direct / `~` family, mono,
centered, 2ch), class, issued, effective, holder (truncated), subject (truncated),
and an urgency chip when effective is within 30 days. The literal `=` and `~`
characters are the product's own notation from the CLI; they stay literal here and
a one-line legend under the toolbar explains them.

## States

Every control has default, hover, focus-visible, active and disabled. Loading uses
three skeleton rows at 40% opacity, never a centered spinner. Empty state teaches
the query vocabulary with three clickable examples. Errors state what failed and
what to do: a stale mirror says `run adwatch update`.

## Browser surfaces

Selection tinted from `--stamp` at 18%, `caret-color: var(--stamp)`, thin themed
scrollbars, `focus-visible` ring 2px `--stamp` with 1px offset, underline offset
2px on links, `font-variant-numeric: tabular-nums` on every numeric column.

## Motion

One authored transition: the drawer. Row hover is a background change only, 90ms.
No page-load choreography, no staggered reveals.
