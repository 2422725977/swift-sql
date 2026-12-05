"""Unit tests for SwiftSQL CLI (--check, --transpile, --mcp) and stdio MCP server."""

from __future__ import annotations

import io
import json

from swiftsql.cli import main as cli_main
from swiftsql.mcp_server import SwiftSQLMCPServer
from swiftsql.prompts import format_assistant_json

SCHEMA = "CREATE TABLE users (id INT, name TEXT, city TEXT);"


def test_cli_check_and_transpile(capsys):
    rc_ok = cli_main(["--check", "SELECT id, name FROM users LIMIT 10", "--dialect", "postgresql", "--json"])
    assert rc_ok == 0
    out_ok = json.loads(capsys.readouterr().out)
    assert out_ok["valid"] is True
    assert out_ok["read_only"] is True

    rc_block = cli_main(["--check", "DROP TABLE users;", "--dialect", "postgresql", "--json"])
    assert rc_block == 2
    out_block = json.loads(capsys.readouterr().out)
    assert out_block["valid"] is False
    assert out_block["read_only"] is False

    rc_syn = cli_main(["--check", "SELECT * FROM WHERE GROUP BY", "--dialect", "postgresql", "--json"])
    assert rc_syn == 2
    assert json.loads(capsys.readouterr().out)["valid"] is False

    rc_tr = cli_main(
        [
            "--transpile",
            "SELECT id, name FROM users LIMIT 5",
            "--from-dialect",
            "sqlite",
            "--to-dialect",
            "postgresql",
            "--json",
        ]
    )
    assert rc_tr == 0
    out_tr = json.loads(capsys.readouterr().out)
    assert out_tr["ok"] is True
    assert "SELECT" in out_tr["sql"]


def test_mcp_server_protocol_and_tools(capsys, monkeypatch):
    calls = {"n": 0}

    def fake_llm(_messages):
        calls["n"] += 1
        if calls["n"] == 1:
            return format_assistant_json(
                answerable=True,
                dialect="postgresql",
                sql="SELECT name FORM users WHERE id = 1",
                tables=["users"],
            )
        if calls["n"] == 2:
            return format_assistant_json(
                answerable=True,
                dialect="postgresql",
                sql="SELECT name FROM users WHERE id = 1",
                plan="Fix FORM -> FROM",
                tables=["users"],
            )
        return format_assistant_json(
            answerable=False,
            dialect="postgresql",
            missing=["phone"],
            note="Schema lacks phone column.",
        )

    server = SwiftSQLMCPServer(llm_caller=fake_llm)

    init_resp = server.handle_message({"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}})
    assert init_resp is not None
    assert init_resp["result"]["serverInfo"]["name"] == "swiftsql"
    assert server.handle_message({"jsonrpc": "2.0", "method": "notifications/initialized"}) is None
    assert server.handle_message({"jsonrpc": "2.0", "id": 2, "method": "ping"}) == {
        "jsonrpc": "2.0",
        "id": 2,
        "result": {},
    }

    tools_resp = server.handle_message({"jsonrpc": "2.0", "id": 3, "method": "tools/list"})
    assert [t["name"] for t in tools_resp["result"]["tools"]] == [
        "validate_sql_query",
        "transpile_sql_query",
        "generate_safe_sql",
    ]

    val_drop = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 4,
            "method": "tools/call",
            "params": {"name": "validate_sql_query", "arguments": {"sql": "DROP TABLE users;", "dialect": "postgresql"}},
        }
    )
    assert val_drop["result"]["structuredContent"]["read_only"] is False
    assert val_drop["result"]["structuredContent"]["valid"] is False

    tr_resp = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 5,
            "method": "tools/call",
            "params": {
                "name": "transpile_sql_query",
                "arguments": {"sql": "SELECT id FROM users LIMIT 3", "source_dialect": "sqlite", "target_dialect": "mysql"},
            },
        }
    )
    assert tr_resp["result"]["structuredContent"]["ok"] is True

    # generate_safe_sql: 1-shot repair + refusal
    gen_repair = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 6,
            "method": "tools/call",
            "params": {
                "name": "generate_safe_sql",
                "arguments": {"schema": SCHEMA, "question": "Get user 1", "dialect": "postgresql"},
            },
        }
    )
    gen_sc = gen_repair["result"]["structuredContent"]
    assert gen_sc["answerable"] is True
    assert gen_sc["repaired"] is True
    assert gen_sc["syntax_valid"] is True

    gen_refusal = server.handle_message(
        {
            "jsonrpc": "2.0",
            "id": 7,
            "method": "tools/call",
            "params": {
                "name": "generate_safe_sql",
                "arguments": {"schema": SCHEMA, "question": "Find user phone numbers", "dialect": "postgresql"},
            },
        }
    )
    assert gen_refusal["result"]["structuredContent"]["answerable"] is False
    assert gen_refusal["result"]["structuredContent"]["missing"] == ["phone"]

    # Stream errors (-32700, -32601, -32602)
    infile = io.StringIO(
        "{broken\n"
        '{"jsonrpc":"2.0","id":10,"method":"nope"}\n'
        '{"jsonrpc":"2.0","id":11,"method":"tools/call","params":{"name":"missing","arguments":{}}}\n'
    )
    outfile = io.StringIO()
    assert server.serve_stream(infile, outfile) == 0
    codes = [json.loads(line)["error"]["code"] for line in outfile.getvalue().splitlines() if line.strip()]
    assert codes == [-32700, -32601, -32602]

    # CLI --mcp smoke test
    monkeypatch.setattr(
        "sys.stdin",
        io.StringIO('{"jsonrpc":"2.0","id":1,"method":"initialize","params":{}}\n'),
    )
    assert cli_main(["--mcp"]) == 0
    cli_out = json.loads(capsys.readouterr().out.strip())
    assert cli_out["result"]["serverInfo"]["name"] == "swiftsql"
