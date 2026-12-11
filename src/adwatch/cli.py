"""adwatch command line."""

from __future__ import annotations

import argparse
import csv
import io
import json
import os
import sys
from collections.abc import Sequence
from datetime import date
from pathlib import Path
from typing import Any

from . import __version__
from .faa import load_faa
from .match import Query, select
from .models import Directive
from .normalize import match_kind
from .serialize import directive_dict
from .sources import EASA_ARCHIVE_URL, SourceError, load_easa
from .store import Store, default_db_path

EXIT_OK = 0
EXIT_PROBLEM = 1

CAVEAT = (
    "Model-level match only: confirm serial number, mod state and embodiment "
    "against the published directive before acting on it."
)

_SUBJECT_WIDTH = 68
_HOLDER_WIDTH = 28


def _date_arg(text: str) -> date:
    try:
        return date.fromisoformat(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected YYYY-MM-DD, got {text!r}") from exc


def _classes_arg(text: str) -> frozenset[str]:
    names = {part.strip().upper() for part in text.split(",") if part.strip()}
    if not names:
        raise argparse.ArgumentTypeError("give at least one publication class")
    return frozenset(names)


def _limit_arg(text: str) -> int:
    try:
        value = int(text)
    except ValueError as exc:
        raise argparse.ArgumentTypeError(f"expected an integer, got {text!r}") from exc
    if value < 0:
        raise argparse.ArgumentTypeError("limit cannot be negative; use 0 for all rows")
    return value


def _clip(text: str, width: int) -> str:
    return text if len(text) <= width else text[: width - 1] + "\u2026"


def _kind(model: str | None, directive: Directive) -> str | None:
    return match_kind(model, directive.models) if model else None


def _line(directive: Directive, kind: str | None) -> str:
    marker = {"exact": "=", "family": "~"}.get(kind or "", " ")
    issued = directive.issue_date.isoformat() if directive.issue_date else "----------"
    effective = directive.effective_date.isoformat() if directive.effective_date else "----------"
    return (
        f"{directive.class_number:<12} {marker} {directive.ad_class:<4} "
        f"{issued} eff {effective}  "
        f"{_clip(directive.holder, _HOLDER_WIDTH):<{_HOLDER_WIDTH}}  "
        f"{_clip(directive.subject, _SUBJECT_WIDTH)}"
        + (f"  (superseded by {directive.superseded_by})" if directive.superseded_by else "")
        + ("" if directive.in_force else "  (not in force)")
    )


GUARD = 0.8  # a source that shrinks by more than a fifth is treated as broken
_CSV_FIELDS = (
    "class_number",
    "class",
    "match",
    "issue_date",
    "effective_date",
    "holder",
    "subject",
    "revision",
    "in_force",
)


def _describe(query: Query, args: argparse.Namespace) -> str:
    parts = []
    if args.text:
        parts.append(f"text {args.text!r}")
    described = query.describe()
    if described != "everything":
        parts.append(described)
    if args.proposed:
        parts.append("proposed included")
    return ", ".join(parts) or "everything"


def _csv(rows: Sequence[Directive], model: str | None) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(_CSV_FIELDS)
    for directive in rows:
        row = directive_dict(directive, model)
        writer.writerow(["" if row[field] is None else row[field] for field in _CSV_FIELDS])
    return buffer.getvalue()


def _markdown(rows: Sequence[Directive], model: str | None) -> str:
    header = ("number", "match", "class", "issued", "effective", "holder", "subject")
    lines = [
        "| " + " | ".join(header) + " |",
        "| " + " | ".join("---" for _ in header) + " |",
    ]
    for directive in rows:
        kind = _kind(model, directive)
        cells = (
            directive.class_number,
            {"exact": "=", "family": "~"}.get(kind or "", ""),
            directive.ad_class,
            directive.issue_date.isoformat() if directive.issue_date else "",
            directive.effective_date.isoformat() if directive.effective_date else "",
            directive.holder,
            directive.subject,
        )
        lines.append("| " + " | ".join(cell.replace("|", "\\|") for cell in cells) + " |")
    return "\n".join(lines)


def cmd_update(args: argparse.Namespace) -> int:
    store = Store(args.db)
    jobs: list[tuple[str, str, list[Directive]]] = []

    if args.file:
        path = Path(args.file)
        jobs.append(("easa", str(path), load_easa(path)))
    else:
        if args.source in ("easa", "all"):
            jobs.append(("easa", args.url, load_easa(url=args.url)))
        if args.source in ("faa", "all"):
            jobs.append(("faa", "federalregister.gov", load_faa(pages=args.faa_pages)))

    for origin, _, directives in jobs:
        before = store.origin_count(origin)
        if before and not args.force and len(directives) < before * GUARD:
            print(
                f"adwatch: {origin} returned {len(directives)} directives while {before} are "
                "mirrored; refusing to replace the mirror (--force accepts it)",
                file=sys.stderr,
            )
            return EXIT_PROBLEM

    for origin, source, directives in jobs:
        inserted, updated, removed, total = store.sync(directives, origin=origin, source=source)
        print(
            f"{origin:<4} {total} directives "
            f"({inserted} new, {updated} changed, {removed} withdrawn)"
        )
    print(f"database: {store.path}")
    return EXIT_OK


def cmd_mcp(args: argparse.Namespace) -> int:
    if args.db is not None:
        os.environ["ADWATCH_DB"] = str(args.db)
    from .mcp import main as mcp_main

    return mcp_main()


def cmd_check(args: argparse.Namespace) -> int:
    query = Query(
        holder=args.holder,
        model=args.model,
        classes=args.klass or frozenset(),
        since=args.since,
        due_before=args.due_before,
        exact=args.exact,
    )
    store = Store(args.db)
    directives = store.all_directives()
    if not directives:
        print("mirror is empty: run `adwatch update` first", file=sys.stderr)
        return EXIT_PROBLEM

    if args.text:
        keys = store.full_text_ids(args.text)
        directives = [directive for directive in directives if directive.key in keys]
    hits = select(directives, query)
    if not args.proposed:
        hits = [directive for directive in hits if directive.in_force]
    shown = hits if args.limit == 0 else hits[: args.limit]

    shape = "json" if args.json else args.format
    if shape == "json":
        payload = [directive_dict(directive, args.model) for directive in shown]
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return EXIT_OK
    if shape == "csv":
        print(_csv(shown, args.model), end="")
        return EXIT_OK
    if shape == "md":
        print(_markdown(shown, args.model))
        return EXIT_OK

    print(f"{len(hits)} directive(s) match: {_describe(query, args)}")
    if args.model and hits:
        legend = (
            "  = published for this type"
            if args.exact
            else "  = published for this type    ~ published for a family that covers it"
        )
        print(legend)
    for directive in shown:
        print(_line(directive, _kind(args.model, directive)))
    if len(shown) < len(hits):
        print(f"... {len(hits) - len(shown)} more (--limit 0 shows all)")
    if hits:
        print()
        print(CAVEAT)
    return EXIT_OK


def cmd_show(args: argparse.Namespace) -> int:
    store = Store(args.db)
    directive, substituted = store.resolve(args.class_number)
    if directive is None:
        print(f"no directive {args.class_number} in the mirror", file=sys.stderr)
        return EXIT_PROBLEM

    print(f"{directive.class_number}  ({directive.ad_class})")
    if substituted:
        print(f"note      : {args.class_number} is not in the mirror; newest revision shown")
    print(f"subject   : {directive.subject}")
    if directive.summary and directive.summary != directive.subject:
        print(f"summary   : {directive.summary}")
    print(f"holder    : {directive.holder}")
    print(f"issued    : {directive.issue_date or '-'}")
    print(f"effective : {directive.effective_date or '-'}")
    if directive.revision:
        print(f"revision  : R{directive.revision} of {directive.base_number}")
    if not directive.in_force:
        print("state     : not in force (proposed or under review)")
    if directive.superseded_by:
        print(f"superseded: by {directive.superseded_by}")
    if directive.models:
        print("designations:")
        for model in directive.models:
            print(f"  - {model}")
    if directive.documents:
        print("documents:")
        for url in directive.documents:
            print(f"  - {url}")
    print()
    print(CAVEAT)
    return EXIT_OK


def cmd_stats(args: argparse.Namespace) -> int:
    store = Store(args.db)
    counts = store.class_counts()
    total = sum(counts.values())
    meta = store.meta()

    print(f"directives : {total}")
    origins = store.origin_counts()
    for origin, count in origins.items():
        print(f"  {origin:<5} {count:>7}")
    unique = len(store.all_directives())
    if unique != total:
        print(f"unique     : {unique} ({total - unique} republished by both sources)")
    print("by class   :")
    for name, count in counts.items():
        print(f"  {name:<5} {count:>7}")
    print(f"database   : {store.path}")
    print(f"last sync  : {meta.get('synced_at', 'never')}")
    print(f"source     : {meta.get('source') or EASA_ARCHIVE_URL}")
    for origin in origins:
        delta = meta.get(f"delta:{origin}")
        if delta:
            print(f"last {origin:<5}: {delta}")
    return EXIT_OK if total else EXIT_PROBLEM


def cmd_serve(args: argparse.Namespace) -> int:
    from .server import serve

    store = Store(args.db)
    if not store.class_counts():
        print("adwatch: the mirror is empty", file=sys.stderr)
        print("adwatch: run 'adwatch update --source all' first", file=sys.stderr)
        return EXIT_PROBLEM
    try:
        serve(store, host=args.host, port=args.port, open_browser=args.open)
    except OSError as exc:
        print(f"adwatch: cannot listen on {args.host}:{args.port}: {exc}", file=sys.stderr)
        return EXIT_PROBLEM
    return EXIT_OK


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="adwatch",
        description=(
            "Check which airworthiness directives apply to an aircraft, "
            "from the published EASA and FAA data."
        ),
        epilog=CAVEAT,
    )
    parser.add_argument("--version", action="version", version=f"adwatch {__version__}")
    subparsers = parser.add_subparsers(dest="command", required=True)

    def add(name: str, help_text: str, handler: Any) -> argparse.ArgumentParser:
        sub = subparsers.add_parser(name, help=help_text, description=help_text)
        sub.add_argument(
            "--db",
            type=Path,
            default=None,
            help=f"mirror path (default: {default_db_path()})",
        )
        sub.set_defaults(handler=handler)
        return sub

    update = add("update", "mirror published directives into the local database", cmd_update)
    update.add_argument(
        "--source",
        choices=("easa", "faa", "all"),
        default="easa",
        help="which authority to mirror (default: easa)",
    )
    update.add_argument("--url", default=EASA_ARCHIVE_URL, help="EASA archive URL")
    update.add_argument(
        "--file", default=None, help="read a saved EASA archive instead of downloading"
    )
    update.add_argument(
        "--faa-pages", type=int, default=5, help="Federal Register pages of 100 to fetch"
    )
    update.add_argument(
        "--force",
        action="store_true",
        help="replace the mirror even when a source returns far fewer rows than before",
    )

    check = add("check", "list directives that apply to an aircraft", cmd_check)
    check.add_argument("--model", default=None, help="type designation, e.g. A320-214")
    check.add_argument("--holder", default=None, help="approval holder, e.g. AIRBUS")
    check.add_argument(
        "--class",
        dest="klass",
        type=_classes_arg,
        default=frozenset(),
        help="publication classes, comma separated (AD, EAD, ADR, PAD)",
    )
    check.add_argument(
        "--since", type=_date_arg, default=None, help="only directives issued on or after"
    )
    check.add_argument(
        "--due-before",
        type=_date_arg,
        default=None,
        help="only directives effective on or before",
    )
    check.add_argument(
        "--exact",
        action="store_true",
        help="only directives published for the exact type, not a covering family",
    )
    check.add_argument("--limit", type=_limit_arg, default=50, help="rows to print; 0 for all")
    check.add_argument(
        "--text",
        "-q",
        default=None,
        help="words that must appear in the subject, summary or holder (full text index)",
    )
    check.add_argument(
        "--proposed",
        action="store_true",
        help="also list proposed (PAD) and under-review (ADR) publications",
    )
    check.add_argument(
        "--format",
        choices=("table", "json", "csv", "md"),
        default="table",
        help="output shape (default: table)",
    )
    check.add_argument(
        "--json", action="store_true", help="machine-readable output; same as --format json"
    )

    show = add("show", "print one directive in full", cmd_show)
    show.add_argument("class_number", help="publication number, e.g. 2026-0203")

    add("stats", "summarise the local mirror", cmd_stats)

    web = add("serve", "serve the register in a browser, loopback only", cmd_serve)
    web.add_argument("--host", default="127.0.0.1", help="interface to bind (default: 127.0.0.1)")
    web.add_argument("--port", type=int, default=8765, help="port to listen on (default: 8765)")
    web.add_argument("--open", action="store_true", help="open the page in the default browser")

    add("mcp", "serve MCP over stdio for agent integration", cmd_mcp)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    try:
        return int(args.handler(args))
    except SourceError as exc:
        print(f"adwatch: {exc}", file=sys.stderr)
        return EXIT_PROBLEM
