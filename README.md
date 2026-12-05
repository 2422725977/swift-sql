<div align="center">

# ⚡ SwiftSQL (`SwiftSQL-3B`)

**Fast, Lightweight, Anti-Hallucination Bilingual Text-to-SQL Model, Read-Only `sqlglot` Guardrail & MCP Server**  
*Starts at 1.80 GB · Runs Offline on Mac / Windows / Linux · Native PostgreSQL / MySQL / SQLite Support*

[![CI](https://github.com/2422725977/swift-sql/actions/workflows/ci.yml/badge.svg)](https://github.com/2422725977/swift-sql/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-Apache%202.0-green.svg)](LICENSE)
[![Hugging Face GGUF](https://img.shields.io/badge/%F0%9F%A4%97%20GGUF-SwiftSQL--3B--GGUF-yellow)](https://huggingface.co/xiain/SwiftSQL-3B-GGUF)
[![Hugging Face LoRA](https://img.shields.io/badge/%F0%9F%A4%97%20LoRA-SwiftSQL--3B--LoRA-blue)](https://huggingface.co/xiain/SwiftSQL-3B-LoRA)
[![Base Model](https://img.shields.io/badge/Base-Qwen2.5--Coder--3B%2F7B-purple)](https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct)
[![Tests](https://img.shields.io/badge/Offline%20Tests-16%20Passed-2ea44f)](#development)

**English** · [**简体中文**](README_zh.md)

<br />

![SwiftSQL Demo](assets/demo.gif)

</div>

---

## 💡 What Is SwiftSQL?

**SwiftSQL** turns plain English or Chinese questions into verified, executable read-only SQL queries—without needing a massive GPU or leaking database schemas to external cloud APIs.

Built for real developer and BI workflows (internal analytics bots, Dify / n8n / Coze pipelines, and AI coding agents via MCP):
* 📊 **Natural-Language BI**: Ask business questions in English or Chinese directly against standard `CREATE TABLE` DDL.
* 🤖 **100% Strict JSON + MCP Ready**: Zero markdown prose overhead, plus a zero-dependency stdio MCP server (`swiftsql-mcp`) and `<2ms` `sqlglot` read-only guardrail.
* 🔒 **100% Offline & Privacy-First**: `1.80 GB` (`Q4_K_M`) to `3.06 GB` (`Q8_0`) GGUF weights run smoothly on everyday laptops (8GB–16GB RAM, CPU-only, Apple Silicon, or 4GB+ GPUs).

---

## ✨ Why SwiftSQL? (5 Core Advantages)

1. **🛡️ Refuses Missing Columns Instead of Hallucinating (`98.77%` Refusal F1)**
   * In production, users constantly ask for columns that don't exist (e.g., asking for a phone number when `users` only has `id, name, city`).
   * While 7B reasoning baselines (`Arctic-R1-7B`) fabricate missing columns (`0.00%` refusal F1), **SwiftSQL** returns `"answerable": false` with explicit `missing` fields.
2. **⚡ Compact & Fast (`4.6×` Faster & `5.7×` Fewer Tokens than 7B Reasoning Models)**
   * Adaptive Auto-Think leaves `"plan": ""` empty on straightforward queries—zero verbose `<think>` token bloat.
3. **🌍 Native Multi-Dialect Support (PostgreSQL / MySQL / SQLite)**
   * Accepts standard `CREATE TABLE` DDL and validates/transpiles across dialects using `sqlglot`.
4. **🔐 Read-Only AST Guardrail & FastAPI Gateway**
   * Blocks `INSERT`, `UPDATE`, `DELETE`, `DROP`, `ALTER`, `CREATE`, `GRANT`, `REVOKE`, and multi-statement injection in `<2ms`.
5. **🔧 Automatic 1-Shot SQL Self-Repair**
   * When syntax verification fails, the gateway feeds the exact parser error back to SwiftSQL for an automatic 1-shot fix.

---

## 📊 Benchmarks

### 1. Pre- vs. Post-Fine-Tuning (300 Multi-Dialect + Missing-Column Refusal Prompts)

| Metric | Base-3B | SwiftSQL-3B | **SwiftSQL-3B + Gateway Repair** | Gain |
| :--- | :---: | :---: | :---: | :---: |
| **Execution Accuracy (`EX`)** | 59.42% | 69.15% | **70.15%** | **+10.73%** |
| **Anti-Hallucination Refusal F1** | 0.00% | **90.41%** | **90.41%** | **+90.41%** |
| **Strict JSON Validity** | 100% | **100%** | **100%** | Zero-regex parsing |
| **Multi-Dialect Syntax Validity** | 99.63% | **97.38%** | **97.38%** | Production-ready |

### 2. Fair Head-to-Head Comparison (Same L4 GPU & Refusal Instructions)

| Metric | **SwiftSQL-3B** | Base-3B | XiYanSQL-3B | Arctic-R1-7B *(7B)* |
| :--- | :---: | :---: | :---: | :---: |
| **Refusal F1** *(higher is safer)* | **98.77%** 🏆 | 67.69% | 9.52% | 0.00% |
| **BIRD Truncated-Schema EX\*** | **4.32%** *(1st in 3B)* | 3.09% | 3.70% | 8.02% |
| **Avg Output Tokens** *(lower is faster)* | **98.9** | 81.5 | 74.0 | 566.3 *(5.7× larger)* |
| **Latency (ms)** *(lower is faster)* | **2,981.7** | 2,364.5 | 2,068.4 | 13,694.1 *(4.6× slower)* |
| **Throughput (QPS)** | **1.10** | 1.48 | 1.53 | 0.08 *(13.8× lower)* |

> **\*Protocol Note**: Public head-to-head evaluation truncated schema input to `5,500` characters (~2,560 tokens), which omits columns on large BIRD schemas (`15k–35k` chars) and lowers absolute EX across all models. Reproducible notebook: [`notebooks/05_public_benchmark.ipynb`](notebooks/05_public_benchmark.ipynb).

---

## 📦 Model Downloads (GGUF & LoRA)

| Variant | Size | Recommended Hardware | Download |
| :--- | :---: | :--- | :---: |
| **SwiftSQL-3B `Q8_0`** *(Recommended)* | **3.06 GB** | Near-lossless quality; **16GB+ RAM** or **6GB+ VRAM** | [🤗 Hugging Face](https://huggingface.co/xiain/SwiftSQL-3B-GGUF) |
| **SwiftSQL-3B `Q4_K_M`** | **1.80 GB** | Ultra-lightweight; **8GB RAM / 4GB VRAM / CPU-only** | [🤗 Hugging Face](https://huggingface.co/xiain/SwiftSQL-3B-GGUF) |
| **SwiftSQL-3B LoRA** | 228 MB | Fine-tuning / research on `Qwen2.5-Coder-3B-Instruct` | [🤗 Hugging Face](https://huggingface.co/xiain/SwiftSQL-3B-LoRA) |

---

## 🚀 Quickstart

### 1. Zero-Dependency MCP Server (`swiftsql-mcp`) & `<2ms` CLI Guardrail

Expose `validate_sql_query`, `transpile_sql_query`, and `generate_safe_sql` to **Claude Desktop, Claude Code, Cursor, or Antigravity** over stdio:

```bash
git clone https://github.com/2422725977/swift-sql.git && cd swift-sql
uv venv && source .venv/bin/activate
uv pip install -e ".[serve]"

# Offline <2ms read-only sqlglot guardrail (0 LLM calls)
swiftsql --check "DROP TABLE users;" --dialect postgresql
swiftsql --transpile "SELECT id, name FROM users LIMIT 10" --from-dialect sqlite --to-dialect postgresql
```

```json
{
  "mcpServers": {
    "swiftsql": {
      "command": "swiftsql-mcp"
    }
  }
}
```

### 2. Run Standalone in Ollama

```bash
# Near-lossless Q8_0 (~3.06 GB)
ollama run hf.co/xiain/SwiftSQL-3B-GGUF:Q8_0

# Compact Q4_K_M (~1.80 GB, 8GB RAM / CPU-only)
ollama run hf.co/xiain/SwiftSQL-3B-GGUF:Q4_K_M
```

### 3. Docker / `llama.cpp` / Production FastAPI Gateway

```bash
# Option A: Containerized FastAPI guardrail gateway
docker build -t swiftsql-gateway .
docker run -d --name swiftsql -p 8000:8000 -e SWIFTSQL_API_KEYS="sk-my-key-1" swiftsql-gateway

# Option B: llama.cpp inference server + local uvicorn gateway
llama-server -hf xiain/SwiftSQL-3B-GGUF:Q8_0 --port 11434 --ctx-size 4096 --parallel 4 --flash-attn
export SWIFTSQL_API_KEYS="sk-my-key-1"
export SWIFTSQL_BACKEND_URL="http://127.0.0.1:11434/v1/chat/completions"
uvicorn serve.api_gateway:app --host 0.0.0.0 --port 8000
```

```bash
curl -s http://127.0.0.1:8000/v1/text2sql \
  -H "Authorization: Bearer sk-my-key-1" \
  -H "Content-Type: application/json" \
  -d '{
    "dialect": "postgresql",
    "schema": "CREATE TABLE orders (id INT, user_id INT, amount NUMERIC, status TEXT);",
    "question": "Top 10 users by total completed order amount"
  }'
```

---

<a id="development"></a>
## 🧪 Development & Repository Structure

```text
swift-sql/
├── .github/workflows/ci.yml # Automated pytest + CLI/MCP smoke + build CI (Python 3.10–3.12)
├── assets/demo.gif          # Terminal demo animation (DROP block, transpile, missing-column refusal)
├── Dockerfile               # Containerized FastAPI safety gateway
├── configs/                 # 3B & 7B training configs
├── notebooks/               # End-to-end Colab training, DPO, GRPO & benchmark notebooks
├── serve/api_gateway.py     # FastAPI gateway (Bearer auth, rate limit, read-only guardrail, 1-shot repair)
├── scripts/                 # HF Model Card updater & demo GIF generator
├── src/swiftsql/
│   ├── dialect.py           # <2ms sqlglot AST syntax, transpilation, & read-only gate
│   ├── prompts.py           # Compact ChatML prompts & JSON response parser
│   ├── cli.py               # `swiftsql` CLI (`--check`, `--transpile`, `--mcp`)
│   ├── mcp_server.py        # Zero-extra-dependency stdio MCP server (`swiftsql-mcp`)
│   ├── data_pipeline.py     # Sandbox prefiltering & SFT dataset synthesis
│   ├── dpo_builder.py       # Execution-guided DPO pair builder
│   └── evaluation.py        # SQLite execution sandbox & metrics
└── tests/                   # 16 offline unit, CLI, MCP, dialect & gateway tests
```

```bash
PYTHONPATH=src pytest -v
```

---

## 🔗 Related Local-First Specialist SLMs

| Project | Domain & Focus | Guardrail & Key Metric | Links |
| :--- | :--- | :--- | :--- |
| **SwiftSQL-3B** *(this repo)* | PostgreSQL / MySQL / SQLite Text-to-SQL | `<2ms` read-only `sqlglot` guardrail + MCP (`98.77%` refusal F1, `100%` JSON) | [GitHub](https://github.com/2422725977/swift-sql) · [🤗 GGUF](https://huggingface.co/xiain/SwiftSQL-3B-GGUF) |
| **SafeShell-3B-v4** | Linux Bash, DevOps & Agent Shell Safety | `<2ms` `bash -n` + ShellCheck + Claude Hook & MCP (`96.0%` MissRec, `98.7%` Clean) | [GitHub](https://github.com/2422725977/safeshell) · [🤗 GGUF](https://huggingface.co/xiain/SafeShell-3B-v4-GGUF) |
| **SwiftCypher-4B** | Neo4j / Memgraph Text-to-Cypher & GraphRAG | `<2ms` AST & edge-direction guardrail + MCP (`#1` 3B–4B EX `70.83%`, `79.17%` ZH) | [GitHub](https://github.com/2422725977/swift-cypher) · [🤗 GGUF](https://huggingface.co/xiain/SwiftCypher-4B-GGUF) |

---

## ⚠️ Production Notes & License

* **Recommended Scope**: Small-to-medium schemas (`<= 10` tables / `< 4,000` chars DDL). For huge schemas, pre-retrieve the top 5–8 relevant tables first.
* **Defense in Depth**: Pair the built-in `sqlglot` read-only guardrail with a read-only database credential in production.
* **License**: Released under the [Apache-2.0 License](LICENSE).
