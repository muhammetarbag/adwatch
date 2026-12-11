"""adwatch command line."""

from __future__ import annotations

import argparse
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
    marker = "=" if kind == "exact" else "~"
    issued = directive.issue_date.isoformat() if directive.issue_date else "----------"
    effective = directive.effective_date.isoformat() if directive.effective_date else "----------"
    return (
        f"{directive.class_number:<12} {marker} {directive.ad_class:<4} "
        f"{issued} eff {effective}  "
        f"{_clip(directive.holder, _HOLDER_WIDTH):<{_HOLDER_WIDTH}}  "
        f"{_clip(directive.subject, _SUBJECT_WIDTH)}"
    )


def _as_dict(directive: Directive, kind: str | None) -> dict[str, Any]:
    return {
        "class_number": directive.class_number,
        "class": directive.ad_class,
        "subject": directive.subject,
        "holder": directive.holder,
        "models": list(directive.models),
        "match": kind,
        "issue_date": directive.issue_date.isoformat() if directive.issue_date else None,
        "effective_date": directive.effective_date.isoformat()
        if directive.effective_date
        else None,
        "documents": list(directive.documents),
    }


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

    for origin, source, directives in jobs:
        inserted, removed, total = store.sync(directives, origin=origin, source=source)
        print(f"{origin:<4} {total} directives ({inserted} new, {removed} withdrawn)")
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

    hits = select(directives, query)
    shown = hits if args.limit == 0 else hits[: args.limit]

    if args.json:
        payload = [_as_dict(d, _kind(args.model, d)) for d in shown]
        print(json.dumps(payload, indent=2, ensure_ascii=False))
        return EXIT_OK

    print(f"{len(hits)} directive(s) match: {query.describe()}")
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
    directive = store.get(args.class_number)
    if directive is None:
        print(f"no directive {args.class_number} in the mirror", file=sys.stderr)
        return EXIT_PROBLEM

    print(f"{directive.class_number}  ({directive.ad_class})")
    print(f"subject   : {directive.subject}")
    print(f"holder    : {directive.holder}")
    print(f"issued    : {directive.issue_date or '-'}")
    print(f"effective : {directive.effective_date or '-'}")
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
    for origin, count in store.origin_counts().items():
        print(f"  {origin:<5} {count:>7}")
    print("by class   :")
    for name, count in counts.items():
        print(f"  {name:<5} {count:>7}")
    print(f"database   : {store.path}")
    print(f"last sync  : {meta.get('synced_at', 'never')}")
    print(f"source     : {meta.get('source') or EASA_ARCHIVE_URL}")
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
    check.add_argument("--json", action="store_true", help="machine-readable output")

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
