# adwatch

Which airworthiness directives apply to an aircraft, answered from published
EASA data. One command to mirror the archive, one command to check a type.

```
$ adwatch check --model A330-941
655 directive(s) match: model A330-941
  = published for this type    ~ published for a family that covers it
2026-0200    = AD   2026-10-20 eff 2026-11-03  AIRBUS S.A.S.  Landing Gear – Tachometer Wiring Harness…
2026-0194    ~ AD   2026-10-12 eff 2026-10-26  AIRBUS S.A.S.  Aircraft Flight Manual Supplement – Abnorma…
2026-0144R1  ~ AD   2026-09-11 eff 2026-09-18  AIRBUS S.A.S.  Stabilizers – Rudder Outer Skin – Inspection
... 652 more (--limit 0 shows all)

Model-level match only: confirm serial number, mod state and embodiment against
the published directive before acting on it.
```

Narrow to directives written for your exact type — on the same data that is
655 hits down to 88:

```
$ adwatch check --model A330-941 --exact
88 directive(s) match: model A330-941, exact type only
```

## What it does

- Mirrors the EASA archive export (**17 000+ publications**: AD, EAD, ADR, PAD)
  into a single local SQLite file.
- Matches a type designation against the published applicability list, folding
  case, dash variants, spacing and split family labels (`A330/A330-841`).
- Marks each hit `=` when the type itself was published and `~` when a covering
  family label was, so a family-wide directive is not mistaken for a type-specific
  one.
- Filters by approval holder, publication class, issue date and exact type.
- Prints the classification you need to find the directive in the official
  source, and the document link.

## What it does not do

**This is a lookup tool, not a compliance record.** The archive states *which
type designations* a directive was raised against. It does not carry serial
number ranges, mod state (pre/post SB), or embodiment status — those live in the
directive text and the aircraft's records. A hit means "this publication is
written for your type, go read it", never "this aircraft is in compliance".

It is not an approved data source. The approved source is
[ad.easa.europa.eu](https://ad.easa.europa.eu/). If this tool and EASA disagree,
EASA is right.

**Coverage is EASA state-of-design.** Directives for products certified by
another authority (Boeing, for example) are published by that authority and
generally reach Europe through validation, not as a fresh EASA directive. So:

```
$ adwatch check --model B737-800
0 directive(s) match: model B737-800
```

is expected, not a bug. FAA directives are on the roadmap.

## Install

```bash
uv tool install git+https://github.com/muhammetarbag/adwatch
# or
pipx install git+https://github.com/muhammetarbag/adwatch
```

Python 3.11 or newer. No runtime dependencies.

## Use

```bash
adwatch update                      # mirror the archive (~10 MB, weekly is plenty)
adwatch stats                       # what is in the mirror
adwatch check --model A320-214      # does anything apply to this type?
adwatch check --model A330-941 --exact
adwatch check --model A320-214 --holder AIRBUS --class AD --since 2026-01-01
adwatch show 2026-0203              # one publication in full
adwatch check --model A320 --json   # machine-readable, includes match kind
```

The mirror lives at `$XDG_DATA_HOME/adwatch/adwatch.db`. Override with
`ADWATCH_DB` or `--db`.

## Matching rules

Designations in the archive are inconsistent, so the comparison is deliberately
narrow and explainable:

| Published | Query | Result | Why |
|---|---|---|---|
| `A330/A330-841` | `A330-841` | `=` | published verbatim |
| `A330/A330-841` | `A330` | `=` | published verbatim |
| `A330/A330-841` | `A330-941` | `~` | covered by the `A330` family label |
| `A3200` | `A320` | no match | prefix does not end on a token boundary |
| `EMB-505 (Phenom 300)` | `Phenom 300` | `=` | parenthesised name is indexed separately |
| `TRENT 1000-AE3` | `ROLLS-ROYCE` | no match | holder matching is separate from model |

Holder matching is token-based and loose (`AIRBUS` finds both `AIRBUS S.A.S.`
and `AIRBUS HELICOPTERS`), so pair it with `--model` to narrow down.

## How a mirror update works

`adwatch update` is a full replace, not an append: rows present in the local
file but absent from the archive are deleted, so `stats` never drifts from the
source. The download is one GET, no key, no scraping.

## Roadmap

- [ ] FAA directives from the Federal Register API
- [ ] due-date window (`--effective-before`, `--due-within`)
- [ ] read the directive PDF and extract serial-number applicability where stated
- [ ] `adwatch mcp` — expose `check` and `show` as MCP tools for agents
- [ ] `adwatch diff` — what was published since the last mirror update

## Licence

MIT.
