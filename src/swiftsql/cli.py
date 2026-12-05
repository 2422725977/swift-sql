"""Command-line interface for SwiftSQL (`--check`, `--transpile`, and `--mcp`)."""

from __future__ import annotations

import argparse
import json
import sys
from typing import Sequence

from swiftsql.dialect import transpile_sql, validate_sql
from swiftsql.mcp_server import SwiftSQLMCPServer


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="swiftsql",
        description="SwiftSQL CLI: <2ms read-only SQL guardrail, dialect transpiler, and stdio MCP server.",
    )
    parser.add_argument(
        "--check",
        metavar="SQL",
        help="Offline <2ms sqlglot AST syntax and read-only safety validation.",
    )
    parser.add_argument(
        "--transpile",
        metavar="SQL",
        help="Transpile SQL between sqlite, postgresql, and mysql dialects.",
    )
    parser.add_argument(
        "--dialect",
        default="postgresql",
        help="Target dialect for --check (postgresql | mysql | sqlite; default: postgresql).",
    )
    parser.add_argument(
        "--from-dialect",
        default="sqlite",
        help="Source dialect for --transpile (default: sqlite).",
    )
    parser.add_argument(
        "--to-dialect",
        default="postgresql",
        help="Target dialect for --transpile (default: postgresql).",
    )
    parser.add_argument(
        "--allow-write",
        action="store_true",
        help="Allow non-read-only SQL statements in --check mode.",
    )
    parser.add_argument("--json", action="store_true", help="Emit structured JSON output.")
    parser.add_argument(
        "--mcp",
        action="store_true",
        help="Start the zero-extra-dependency stdio MCP server (same as swiftsql-mcp).",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    if args.mcp:
        return SwiftSQLMCPServer().serve_stream(sys.stdin, sys.stdout)

    if args.check is not None:
        res = validate_sql(
            args.check,
            dialect=args.dialect,
            require_read_only=not args.allow_write,
        )
        payload = {
            "valid": res.valid,
            "read_only": res.read_only,
            "dialect": res.dialect,
            "normalized_sql": res.normalized_sql,
            "tables": res.tables,
            "error": res.error,
        }
        if args.json:
            print(json.dumps(payload, ensure_ascii=False, indent=2))
        else:
            badge = "[PASS]" if res.valid else ("[BLOCKED]" if not res.read_only else "[INVALID]")
            print(f"{badge} ({res.dialect}) :: {res.normalized_sql or args.check}")
            if res.error:
                print(f"  Error: {res.error}")
        return 0 if res.valid else 2

    if args.transpile is not None:
        out_sql = transpile_sql(
            args.transpile,
            source_dialect=args.from_dialect,
            target_dialect=args.to_dialect,
        )
        if args.json:
            print(
                json.dumps(
                    {
                        "ok": out_sql is not None,
                        "source_dialect": args.from_dialect,
                        "target_dialect": args.to_dialect,
                        "sql": out_sql or "",
                    },
                    ensure_ascii=False,
                    indent=2,
                )
            )
        elif out_sql is not None:
            print(out_sql)
        else:
            print("Transpilation failed.", file=sys.stderr)
        return 0 if out_sql is not None else 2

    parser.print_help()
    return 1


if __name__ == "__main__":
    raise SystemExit(main())
