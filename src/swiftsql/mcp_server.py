"""Zero-extra-dependency stdio MCP server (`swiftsql-mcp`) for SwiftSQL guardrails & Text-to-SQL."""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.request
from typing import Any, Callable, Sequence, TextIO

from swiftsql import __version__
from swiftsql.dialect import normalize_dialect, transpile_sql, validate_sql
from swiftsql.prompts import (
    build_generation_messages,
    build_repair_messages,
    parse_model_response,
)

PROTOCOL_VERSION = "2024-11-05"
SERVER_NAME = "swiftsql"
SERVER_VERSION = __version__

LLMCaller = Callable[[list[dict[str, str]]], str]

TOOLS: list[dict[str, Any]] = [
    {
        "name": "validate_sql_query",
        "description": (
            "Audit a SQL statement offline in <2ms using sqlglot AST syntax verification and "
            "read-only safety blocking across PostgreSQL, MySQL, and SQLite (0 LLM calls)."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "sql": {
                    "type": "string",
                    "description": "Raw SQL statement to validate.",
                },
                "dialect": {
                    "type": "string",
                    "description": "Target SQL dialect: postgresql, mysql, or sqlite.",
                    "default": "postgresql",
                },
                "require_read_only": {
                    "type": "boolean",
                    "description": "Block INSERT/UPDATE/DELETE/DROP/ALTER/DDL mutations.",
                    "default": True,
                },
            },
            "required": ["sql"],
            "additionalProperties": False,
        },
    },
    {
        "name": "transpile_sql_query",
        "description": (
            "Transpile a SQL query between sqlite, postgresql, and mysql dialects with AST round-trip verification."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "sql": {
                    "type": "string",
                    "description": "SQL query to transpile.",
                },
                "source_dialect": {
                    "type": "string",
                    "description": "Source SQL dialect (sqlite, postgresql, mysql).",
                    "default": "sqlite",
                },
                "target_dialect": {
                    "type": "string",
                    "description": "Target SQL dialect (sqlite, postgresql, mysql).",
                    "default": "postgresql",
                },
            },
            "required": ["sql"],
            "additionalProperties": False,
        },
    },
    {
        "name": "generate_safe_sql",
        "description": (
            "Translate a natural-language question (EN or ZH) into a read-only, dialect-verified SQL query "
            "via a local Ollama or OpenAI-compatible SwiftSQL-3B backend with 1-shot self-repair and missing-column refusal."
        ),
        "inputSchema": {
            "type": "object",
            "properties": {
                "schema": {
                    "type": "string",
                    "description": "CREATE TABLE DDL schema statements.",
                },
                "question": {
                    "type": "string",
                    "description": "Natural language question (English or Chinese).",
                },
                "dialect": {
                    "type": "string",
                    "description": "Target SQL dialect: postgresql, mysql, or sqlite.",
                    "default": "postgresql",
                },
                "mode": {
                    "type": "string",
                    "description": "Auto-Think mode: auto, fast, or think.",
                    "default": "auto",
                },
                "allow_repair": {
                    "type": "boolean",
                    "description": "Automatically run 1-shot SQL self-repair on syntax error.",
                    "default": True,
                },
            },
            "required": ["schema", "question"],
            "additionalProperties": False,
        },
    },
]

_TOOL_NAMES = frozenset(t["name"] for t in TOOLS)


def _default_llm_caller(messages: list[dict[str, str]]) -> str:
    backend_url = os.getenv("SWIFTSQL_BACKEND_URL", "http://127.0.0.1:11434/v1/chat/completions")
    model_name = os.getenv("SWIFTSQL_MODEL_NAME", "hf.co/xiain/SwiftSQL-3B-GGUF:Q8_0")
    api_key = os.getenv("SWIFTSQL_BACKEND_API_KEY", "")
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    payload = json.dumps(
        {
            "model": model_name,
            "messages": messages,
            "temperature": 0.0,
            "max_tokens": 512,
        }
    ).encode("utf-8")
    req = urllib.request.Request(backend_url, data=payload, headers=headers, method="POST")
    with urllib.request.urlopen(req, timeout=30.0) as resp:
        data = json.loads(resp.read().decode("utf-8"))
    return str(data["choices"][0]["message"]["content"])


def _rpc_result(msg_id: Any, result: dict[str, Any]) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "result": result}


def _rpc_error(msg_id: Any, code: int, message: str) -> dict[str, Any]:
    return {"jsonrpc": "2.0", "id": msg_id, "error": {"code": code, "message": message}}


def _tool_response(payload: dict[str, Any], is_error: bool = False) -> dict[str, Any]:
    return {
        "content": [
            {
                "type": "text",
                "text": json.dumps(payload, ensure_ascii=False, indent=2),
            }
        ],
        "structuredContent": payload,
        "isError": is_error,
    }


class SwiftSQLMCPServer:
    """Newline-delimited JSON-RPC 2.0 stdio server exposing SwiftSQL tools."""

    def __init__(self, llm_caller: LLMCaller | None = None) -> None:
        self._llm_caller = llm_caller or _default_llm_caller

    def _call_tool(self, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
        if name == "validate_sql_query":
            sql = arguments.get("sql")
            if not isinstance(sql, str) or not sql.strip():
                return _tool_response({"error": "Missing required non-empty 'sql' string."}, is_error=True)
            dialect = str(arguments.get("dialect", "postgresql") or "postgresql")
            require_read_only = bool(arguments.get("require_read_only", True))
            try:
                res = validate_sql(sql, dialect=dialect, require_read_only=require_read_only)
            except ValueError as exc:
                return _tool_response({"error": str(exc)}, is_error=True)
            return _tool_response(
                {
                    "valid": res.valid,
                    "read_only": res.read_only,
                    "dialect": res.dialect,
                    "normalized_sql": res.normalized_sql,
                    "tables": res.tables,
                    "error": res.error,
                }
            )

        if name == "transpile_sql_query":
            sql = arguments.get("sql")
            if not isinstance(sql, str) or not sql.strip():
                return _tool_response({"error": "Missing required non-empty 'sql' string."}, is_error=True)
            src = str(arguments.get("source_dialect", "sqlite") or "sqlite")
            tgt = str(arguments.get("target_dialect", "postgresql") or "postgresql")
            try:
                src_norm = normalize_dialect(src)
                tgt_norm = normalize_dialect(tgt)
            except ValueError as exc:
                return _tool_response({"error": str(exc)}, is_error=True)
            transpiled = transpile_sql(sql, source_dialect=src_norm, target_dialect=tgt_norm)
            return _tool_response(
                {
                    "ok": transpiled is not None,
                    "source_dialect": src_norm,
                    "target_dialect": tgt_norm,
                    "sql": transpiled or "",
                },
                is_error=transpiled is None,
            )

        if name == "generate_safe_sql":
            schema = arguments.get("schema")
            question = arguments.get("question")
            if not isinstance(schema, str) or not schema.strip():
                return _tool_response({"error": "Missing required non-empty 'schema' string."}, is_error=True)
            if not isinstance(question, str) or not question.strip():
                return _tool_response({"error": "Missing required non-empty 'question' string."}, is_error=True)
            try:
                dialect = normalize_dialect(str(arguments.get("dialect", "postgresql") or "postgresql"))
            except ValueError as exc:
                return _tool_response({"error": str(exc)}, is_error=True)
            mode = str(arguments.get("mode", "auto") or "auto")
            allow_repair = bool(arguments.get("allow_repair", True))

            try:
                gen_msgs = build_generation_messages(
                    schema=schema,
                    question=question,
                    dialect=dialect,
                    mode=mode,
                )
                raw = self._llm_caller(gen_msgs)
            except Exception as exc:
                return _tool_response(
                    {
                        "error": f"SwiftSQL backend unavailable: {exc}",
                        "hint": "Ensure Ollama or llama-server is running, or use validate_sql_query / transpile_sql_query offline.",
                    },
                    is_error=True,
                )

            parsed = parse_model_response(raw, default_dialect=dialect)
            if not parsed["answerable"]:
                return _tool_response(
                    {
                        "answerable": False,
                        "dialect": dialect,
                        "sql": "",
                        "plan": parsed["plan"],
                        "tables": [],
                        "missing": parsed["missing"],
                        "note": parsed["note"] or "Schema lacks required fields.",
                        "repaired": False,
                        "syntax_valid": True,
                    }
                )

            val = validate_sql(parsed["sql"], dialect=dialect, require_read_only=True)
            repaired = False
            if (not val.valid) and allow_repair:
                try:
                    repair_msgs = build_repair_messages(
                        schema=schema,
                        question=question,
                        broken_sql=parsed["sql"],
                        error_message=val.error,
                        dialect=dialect,
                    )
                    raw_repaired = self._llm_caller(repair_msgs)
                    parsed_repaired = parse_model_response(raw_repaired, default_dialect=dialect)
                    if parsed_repaired["answerable"] and parsed_repaired["sql"]:
                        val_repaired = validate_sql(
                            parsed_repaired["sql"], dialect=dialect, require_read_only=True
                        )
                        if val_repaired.valid:
                            parsed = parsed_repaired
                            val = val_repaired
                            repaired = True
                except Exception:
                    pass

            if not val.read_only:
                return _tool_response(
                    {
                        "answerable": False,
                        "dialect": dialect,
                        "sql": "",
                        "error": "Blocked unsafe non-read-only SQL query.",
                        "read_only": False,
                    },
                    is_error=True,
                )

            return _tool_response(
                {
                    "answerable": True,
                    "dialect": dialect,
                    "sql": val.normalized_sql if val.valid else parsed["sql"],
                    "plan": parsed["plan"],
                    "tables": val.tables or parsed["tables"],
                    "missing": [],
                    "note": "" if val.valid else val.error,
                    "repaired": repaired,
                    "syntax_valid": val.valid,
                }
            )

        raise KeyError(name)

    def handle_message(self, msg: dict[str, Any]) -> dict[str, Any] | None:
        """Handle a single decoded JSON-RPC message. Returns `None` for notifications."""
        if not isinstance(msg, dict):
            return _rpc_error(None, -32600, "Invalid Request")

        has_id = "id" in msg
        msg_id = msg.get("id")
        method = msg.get("method")
        if not isinstance(method, str):
            return _rpc_error(msg_id, -32600, "Invalid Request: missing method") if has_id else None

        if not has_id:
            return None

        if method == "initialize":
            return _rpc_result(
                msg_id,
                {
                    "protocolVersion": PROTOCOL_VERSION,
                    "capabilities": {"tools": {}},
                    "serverInfo": {
                        "name": SERVER_NAME,
                        "version": SERVER_VERSION,
                    },
                },
            )

        if method == "ping":
            return _rpc_result(msg_id, {})

        if method == "tools/list":
            return _rpc_result(msg_id, {"tools": TOOLS})

        if method == "tools/call":
            params = msg.get("params")
            if not isinstance(params, dict):
                return _rpc_error(msg_id, -32602, "Invalid params: expected object")
            tool_name = params.get("name")
            if not isinstance(tool_name, str) or tool_name not in _TOOL_NAMES:
                return _rpc_error(msg_id, -32602, f"Unknown tool: {tool_name!r}")
            arguments = params.get("arguments")
            if arguments is None:
                arguments = {}
            if not isinstance(arguments, dict):
                return _rpc_error(msg_id, -32602, "Invalid params: 'arguments' must be an object")
            return _rpc_result(msg_id, self._call_tool(tool_name, arguments))

        return _rpc_error(msg_id, -32601, f"Method not found: {method}")

    def serve_stream(self, infile: TextIO, outfile: TextIO) -> int:
        """Read JSON-RPC lines from `infile` and write single-line responses to `outfile`."""
        for raw_line in infile:
            line = raw_line.strip()
            if not line:
                continue
            try:
                msg = json.loads(line)
            except json.JSONDecodeError as exc:
                err = _rpc_error(None, -32700, f"Parse error: {exc}")
                outfile.write(json.dumps(err, ensure_ascii=False) + "\n")
                outfile.flush()
                continue

            resp = self.handle_message(msg)
            if resp is not None:
                outfile.write(json.dumps(resp, ensure_ascii=False) + "\n")
                outfile.flush()
        return 0


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="swiftsql-mcp",
        description="SwiftSQL zero-extra-dependency stdio MCP server.",
    )
    parser.add_argument("--version", action="store_true", help="Print version and exit.")
    args = parser.parse_args(argv)
    if args.version:
        print(f"{SERVER_NAME} {SERVER_VERSION}")
        return 0
    return SwiftSQLMCPServer().serve_stream(sys.stdin, sys.stdout)


if __name__ == "__main__":
    raise SystemExit(main())
