# adwatch

Which airworthiness directives apply to an aircraft, answered from published
EASA and FAA data. One command to mirror a source, one command to check a type.

![adwatch checking a type](docs/demo.gif)

```
$ adwatch check --model A330-941
660 directive(s) match: model A330-941
  = published for this type    ~ published for a family that covers it
2026-0200    = AD   2026-10-20 eff 2026-11-03  AIRBUS S.A.S.  Landing Gear – Tachometer Wiring Harness…
2026-0194    ~ AD   2026-10-12 eff 2026-10-26  AIRBUS S.A.S.  Aircraft Flight Manual Supplement – Abnorma…
2026-0144R1  ~ AD   2026-09-11 eff 2026-09-18  AIRBUS S.A.S.  Stabilizers – Rudder Outer Skin – Inspection
... 652 more (--limit 0 shows all)

Model-level match only: confirm serial number, mod state and embodiment against
the published directive before acting on it.
```

Narrow to directives written for your exact type — on the same data that is
660 hits down to 93 (counts move as the feeds grow; these are the 2026-12-11
mirror):

```
$ adwatch check --model A330-941 --exact
93 directive(s) match: model A330-941, exact type only
```

Boeing types are certified by the FAA, so EASA lists them under a `US-` number
and writes the designation `737-800`. `B737-800` is accepted for that:

```
$ adwatch check --model B737-800 --limit 2
560 directive(s) match: model B737-800
US-2026-20-14  = AD   2026-10-21 eff 2026-11-23  BOEING  Stabilizers - Horizontal Stabilizer Pivot Hinges…
US-2026-20-13  = AD   2026-10-21 eff 2026-11-23  BOEING  Equipment/Furnishings - Passenger Service Unit…
... 558 more (--limit 0 shows all)
```

## What it does

- Mirrors the EASA archive export (**17,454 publications**: AD, EAD, ADR, PAD)
  into a single local SQLite file.
- Mirrors FAA airworthiness directives from the Federal Register API into the
  same file, keyed by the AD number carried in `docket_ids`. This is the recent
  American feed; EASA already lists validated FAA directives under `US-` numbers.
- Keeps the two sources independent: refreshing one never deletes the other.
- Matches a type designation against the published applicability list, folding
  case, dash variants, spacing, split family labels (`A330/A330-841`) and the
  Boeing `B` prefix.
- Marks each hit `=` when the type itself was published and `~` when a covering
  family label was, so a family-wide directive is not mistaken for a type-specific
  one.
- Filters by approval holder, publication class, issue date, exact type and
  effective date (`--due-before`).
- Serves the same lookups to agents over MCP with `adwatch mcp`.
- Serves them to people in a browser with `adwatch serve`: one page, no
  dependencies, offline.

## What it does not do

**This is a lookup tool, not a compliance record.** The sources state *which
type designations* a directive was raised against. Neither carries serial number
ranges, mod state (pre/post SB), or embodiment status — those live in the
directive text and the aircraft's records. A hit means "this publication is
written for your type, go read it", never "this aircraft is in compliance".

It is not an approved data source. The approved source is the authority's own
publication: [ad.easa.europa.eu](https://ad.easa.europa.eu/) for EASA, the FAA's
published directive for FAA. If this tool and the authority disagree, the
authority is right.

**Coverage follows what each authority publishes.** The EASA archive already
lists FAA directives that have been validated for Europe, under `US-` numbers.
The Federal Register source adds the recent American feed, not a substitution for
it. A type that returns nothing here may still have directives — check the
authority's own register before concluding anything.

## Install

Not on PyPI yet. Install a pinned tag rather than the moving `main`:

```bash
uv tool install git+https://github.com/muhammetarbag/adwatch@0.3.1
```

The repository is private, so the release assets are not publicly fetchable:
`uv tool install <release URL>` gets a 404, because the download needs
credentials `uv` does not forward. Fetch the pinned wheel yourself and install
the file instead:

```bash
gh release download 0.3.1 -R muhammetarbag/adwatch -p '*.whl' -D /tmp/adwatch
uv tool install /tmp/adwatch/adwatch-0.3.1-py3-none-any.whl
```

Python 3.11 or newer. No runtime dependencies.

## Use

```bash
adwatch update                      # EASA archive (~10 MB, weekly is plenty)
adwatch update --source faa         # FAA from the Federal Register
adwatch update --source all         # both
adwatch stats                       # what is in the mirror, per source
adwatch check --model A320-214
adwatch check --model A330-941 --exact
adwatch check --model B737-800 --holder BOEING --class AD
adwatch check --model A320-214 --since 2026-01-01 --due-before 2026-12-31
adwatch check -q "landing gear"     # words from the subject or abstract
adwatch check --model A320 --proposed   # include PAD and ADR, which are not in force
adwatch check --model A320-214 --format csv   # csv, md, json or table
adwatch show 2026-0203              # one publication in full
adwatch show 2021-0139              # resolves to the newest revision on file
adwatch mcp                         # MCP over stdio
adwatch serve --open                # the register in a browser
```

The mirror lives at `$XDG_DATA_HOME/adwatch/adwatch.db`. Override with
`ADWATCH_DB` or `--db`.

## Web interface

`adwatch serve` puts the same mirror on `127.0.0.1:8765` in a single page with no
build step and no network calls. Nothing leaves the machine: it binds loopback
and the HTML is shipped inside the package.

![The register with one record open](docs/ui-dark.png)

```bash
adwatch serve --open                # port 8765, opens the browser
adwatch serve --port 9000           # somewhere else
```

- Filters by type, holder, class, issue date and effective date, with the
  `=` / `~` distinction kept visible in its own column.
- Free-text search over subject, abstract, holder and designations; every word
  has to appear.
- Proposed (`PAD`) and under-review (`ADR`) publications are hidden until you ask
  for them, because none of them is in force yet.
- Every query is a URL: `/?model=A320-214&due_before=2027-01-01` can be bookmarked
  or pasted to a colleague, and `#2026-0176` opens that record.
- Keyboard: `/` focuses the type field, arrow keys walk the rows, `Enter` opens a
  record, `Esc` closes it, `t` switches theme.
- Light and dark, following the system until you toggle it.

![The same register in daylight](docs/ui-light.png)

## Matching rules

Designations in the sources are inconsistent, so the comparison is deliberately
narrow and explainable:

| Published | Query | Result | Why |
|---|---|---|---|
| `A330/A330-841` | `A330-841` | `=` | published verbatim |
| `A330/A330-841` | `A330-941` | `~` | covered by the `A330` family label |
| `737-800` | `B737-800` | `=` | the Boeing `B` prefix is optional |
| `A3200` | `A320` | no match | prefix does not end on a token boundary |
| `EMB-505 (Phenom 300)` | `Phenom 300` | `=` | parenthesised name is indexed separately |
| `TRENT 1000-AE3` | `ROLLS-ROYCE` | no match | holder matching is separate from model |

Holder matching is token-based and loose (`AIRBUS` finds both `AIRBUS S.A.S.`
and `AIRBUS HELICOPTERS`), so pair it with `--model` to narrow down.

## What a row carries

- **Revision.** `2021-0139R2` is revision 2 of `2021-0139`. The badge and
  `show 2021-0139` both resolve to the newest revision in the mirror, because the
  archive ships only the current one.
- **State.** A publication is in force when it carries an effective date. Every
  `PAD` and `ADR` row in the archive is without one, so those 203 rows are marked
  out of force and kept out of results unless asked for.
- **One rule, one row.** EASA republishes foreign directives under its own
  numbering (`US-2026-25-03` for FAA `AD 2026-25-03`). Both sources collapse to a
  single row: EASA contributes the subject and dates, the Federal Register adds
  its abstract as a summary and its own link. 98 rows are merged today.
- **Summary.** Federal Register records have no short subject, so the abstract is
  stored as `summary` and the row's subject is its first sentence. The drawer
  labels it; nothing pretends an abstract is a title.

## MCP

`adwatch mcp` speaks newline-delimited JSON-RPC 2.0 over stdin/stdout and exposes
`check`, `show` and `stats`. `check` takes the same filters as the CLI — `model`,
`holder`, `class`, `since`, `due_before`, `exact`, `text`, `proposed`, `limit`.
Protocol frames go to stdout, diagnostics to stderr.

```json
{"mcpServers": {"adwatch": {"command": "adwatch", "args": ["mcp"]}}}
```

## Updating a mirror

Each source is replaced independently, so `--source faa` never deletes EASA rows
and `--source easa` never deletes FAA rows. Within a source the update is a full
replace: rows that disappear upstream disappear locally, so `stats` cannot drift.

That replace is guarded: if a source returns fewer than 80% of the rows already
mirrored, `update` refuses and exits non-zero rather than wiping the mirror on a
truncated or half-broken fetch. `--force` accepts it. `update` also reports what
changed — new, changed, withdrawn — and stores the same line under `delta:`.

## Roadmap

- [ ] serial-number applicability extracted from the directive text where stated
- [ ] the FAA's own subject line, which needs the Dynamic Regulatory System: the
      Federal Register only publishes the abstract
- [ ] pagination and rate-limit handling for larger FAA backfills

## Development

```bash
uv sync --extra dev
uv run pytest                          # 109 tests, fixtures only, no network
uv run ruff check . && uv run ruff format --check .
```

CI runs the same checks on Python 3.11, 3.12 and 3.13. Pushing a tag that starts
with a digit (`0.2.0`) lints, tests, builds and attaches the wheel and sdist to
the GitHub release.

## Rebuilding the demo GIF

```bash
vhs docs/demo.tape
```

## Licence

MIT.
