<div align="center">

# ⚡ SwiftSQL (`SwiftSQL-3B`)

**轻量、极速、不瞎编字段的中英双语 Text-to-SQL 模型、只读 `sqlglot` 护栏与 MCP 服务**  
*仅 1.80 GB 起步｜Windows / Mac / Linux 都能跑｜原生支持 PostgreSQL / MySQL / SQLite｜直接接入业务库与 AI Agent*

[![CI](https://github.com/2422725977/swift-sql/actions/workflows/ci.yml/badge.svg)](https://github.com/2422725977/swift-sql/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/License-Apache%202.0-green.svg)](LICENSE)
[![Hugging Face GGUF](https://img.shields.io/badge/%F0%9F%A4%97%20下载模型-SwiftSQL--3B--GGUF-yellow)](https://huggingface.co/xiain/SwiftSQL-3B-GGUF)
[![Hugging Face LoRA](https://img.shields.io/badge/%F0%9F%A4%97%20微调权重-SwiftSQL--3B--LoRA-blue)](https://huggingface.co/xiain/SwiftSQL-3B-LoRA)
[![Base Model](https://img.shields.io/badge/Base-Qwen2.5--Coder--3B%2F7B-purple)](https://huggingface.co/Qwen/Qwen2.5-Coder-3B-Instruct)
[![Tests](https://img.shields.io/badge/离线单测-16%20Passed-2ea44f)](#development)

[**English**](README.md) · **简体中文**

<br />

![SwiftSQL Demo](assets/demo.gif)

</div>

---

## 💡 SwiftSQL 是什么？能帮你做什么？

简单来说，**SwiftSQL 能把你的中文或英文大白话，快速、准确地翻译成可以直接运行的只读 SQL 查询语句**。

它不是只能看个热闹的“论文玩具”，而是专门为 **真实开发、内部 BI 查数与 AI Agent 安全落地** 打造的轻量方案——自带 `<2ms` 只读 `sqlglot` 护栏与零额外依赖 stdio MCP Server（`swiftsql-mcp`）。

### 适用场景
* 📊 **内部自然语言查数**：运营、产品直接用中文问“上个月复购率最高的前 10 个商品”，自动生成可执行 SQL。
* 🤖 **AI Agent / MCP / 自动化工作流**：输出 **100% 严格 JSON**，同时提供 `swiftsql-mcp` 给 Claude Code / Cursor / Dify / n8n 调用。
* 🔒 **私有数据本地离线运行**：体积仅 **1.80GB ～ 3.06GB**，普通笔记本、台式机、公司内网小服务器（Windows / Mac / Linux，有无独显均可）都能流畅离线运行，**数据库结构与业务数据完全不出内网、零 API 费用**。

---

## ✨ 为什么选择 SwiftSQL？（5 大核心优势）

1. **🛡️ 不瞎编字段，表里没有就老实告诉你（防幻觉拒答率 98.77%）**
   * 真实业务里，用户经常问数据库里根本没存的信息（比如表里只有姓名和城市，却问“查手机号”）。
   * 公开横评中，7B 强化学习模型 `Arctic-R1-7B` 仍会 **100% 瞎编列名**（拒答 F1 `0.00%`）；而 **SwiftSQL** 明确返回 `"answerable": false` 并列出缺失字段。
2. **⚡ 轻量极速，普通电脑也能跑（比 7B 思考模型快 4.6 倍、省 5.7 倍字数）**
   * 最小量化版仅 **1.80GB**（`Q4_K_M`），近无损版仅 **3.06GB**（`Q8_0`）；简单查询直接秒出 SQL，不写几百字的废话思考过程。
3. **🌍 直接支持主流生产数据库 + 中英双语**
   * 直接粘贴标准 `CREATE TABLE` 建表语句，支持 **PostgreSQL / MySQL / SQLite** 三大主流数据库方言互转与校验。
4. **📦 100% 严格 JSON 输出 + 只读安全护栏**
   * `<2ms` 拦截 `DROP / DELETE / UPDATE / INSERT / ALTER` 及多语句注入。
5. **🔧 写错语法自动自我修复**
   * 网关与 MCP Server 内置毫秒级 SQL 语法预检；若生成语法错误，自动回传给模型做 **1-Shot 自修复**。

---

## 📊 实测效果对比

### 1. 同模型微调前后对比（300 道中英多方言 + 缺列拒答测试题）

| 指标 | 原始基座 (Base-3B) | SwiftSQL-3B (微调后) | **SwiftSQL-3B + 网关自修复** | 提升幅度 |
| :--- | :---: | :---: | :---: | :---: |
| **执行准确率 (EX)** | 59.42% | 69.15% | **70.15%** | **+10.73%** |
| **防幻觉拒答 (Refusal F1)** | 0.00% | **90.41%** | **90.41%** | **+90.41%** |
| **严格 JSON 合规率** | 100% | **100%** | **100%** | 零废话直接解析 |
| **多方言语法合法率** | 99.63% | **97.38%** | **97.38%** | 稳健可用 |

### 2. 与业内知名开源 SQL 模型同台横评（相同 L4 GPU 与拒答提示条件）

| 评测维度 | **SwiftSQL-3B** | Base-3B | XiYanSQL-3B | Arctic-R1-7B *(7B)* |
| :--- | :---: | :---: | :---: | :---: |
| **防幻觉拒答 F1** *(越高越安全)* | **98.77%** 🏆 | 67.69% | 9.52% | 0.00% |
| **BIRD 截断表 SQLite 执行率\*** | **4.32%** *(3B 第一)* | 3.09% | 3.70% | 8.02% |
| **平均输出 Token 数** *(越少越快)* | **98.9** | 81.5 | 74.0 | 566.3 *(多 5.7 倍)* |
| **单次响应耗时 (ms)** *(越低越快)* | **2,981.7** | 2,364.5 | 2,068.4 | 13,694.1 *(慢 4.6 倍)* |
| **并发吞吐 (QPS)** | **1.10** | 1.48 | 1.53 | 0.08 *(低 13.8 倍)* |

> **\*透明口径说明**：该公开横评统一限制了单题表结构输入不超过 `5,500` 字符（约 2,560 token），完整复现脚本见 [`notebooks/05_public_benchmark.ipynb`](notebooks/05_public_benchmark.ipynb)。

---

## 📦 模型下载（全平台通用 GGUF）

| 模型版本 | 大小 | 推荐硬件 / 使用场景 | 下载地址 |
| :--- | :---: | :--- | :---: |
| **SwiftSQL-3B `Q8_0`** *(推荐)* | **3.06 GB** | 精度几乎无损；推荐 **16GB+ 内存电脑** 或 **6GB+ 显存显卡** | [🤗 Hugging Face](https://huggingface.co/xiain/SwiftSQL-3B-GGUF) |
| **SwiftSQL-3B `Q4_K_M`** | **1.80 GB** | 极致轻快省空间；**8GB 内存笔记本 / 4GB 显存 / 纯 CPU** 都能轻松跑 | [🤗 Hugging Face](https://huggingface.co/xiain/SwiftSQL-3B-GGUF) |
| **SwiftSQL-3B LoRA 权重** | 228 MB | 适合开发者结合 `Qwen2.5-Coder-3B-Instruct` 做二次微调 | [🤗 Hugging Face](https://huggingface.co/xiain/SwiftSQL-3B-LoRA) |

---

## 🚀 30 秒快速上手（Windows / Mac / Linux 通用）

### 方式 1：零额外依赖 MCP 服务（`swiftsql-mcp`）与 `<2ms` CLI 护栏

无需额外依赖即可将 `validate_sql_query`、`transpile_sql_query` 与 `generate_safe_sql` 接入 **Claude Desktop、Claude Code、Cursor 或 Antigravity**：

```bash
git clone https://github.com/2422725977/swift-sql.git && cd swift-sql
uv venv && source .venv/bin/activate
uv pip install -e ".[serve]"

# 零大模型 <2ms 静态只读安全检查与方言转换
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

### 方式 2：用 Ollama 一行命令直接运行

```bash
# 推荐：运行近无损 Q8_0 版（约 3.1GB）
ollama run hf.co/xiain/SwiftSQL-3B-GGUF:Q8_0

# 8GB 内存或纯 CPU 轻薄本：运行 1.8GB 极速版
ollama run hf.co/xiain/SwiftSQL-3B-GGUF:Q4_K_M
```

### 方式 3：Docker / `llama.cpp` / 生产级 FastAPI 网关

```bash
# 方式 A：构建并运行容器化 FastAPI 安全网关
docker build -t swiftsql-gateway .
docker run -d --name swiftsql -p 8000:8000 -e SWIFTSQL_API_KEYS="sk-my-key-1" swiftsql-gateway

# 方式 B：llama.cpp 推理服务 + 本地 FastAPI 网关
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
    "question": "统计每个用户的已完成订单总金额，按总金额降序取前 10 名"
  }'
```

---

<a id="development"></a>
## 🧪 本地测试与项目目录

```text
swift-sql/
├── .github/workflows/ci.yml # Python 3.10–3.12 自动化 pytest + CLI/MCP 冒烟 + 打包 CI
├── assets/demo.gif          # 终端实录动图（删表拦截 / 方言转换 / 缺列拒答）
├── Dockerfile               # 容器化 FastAPI 护栏网关
├── configs/                 # 3B 与 7B 训练配置
├── notebooks/               # 从训练、评测、横评到发布 Hugging Face 的 5 份完整 Colab Notebook
├── serve/api_gateway.py     # FastAPI 护栏网关 (鉴权、限流、只读拦截、1-Shot 修复)
├── scripts/                 # HF 模型卡更新脚本与 Demo GIF 生成器
├── src/swiftsql/
│   ├── dialect.py           # <2ms sqlglot 语法、方言转换与只读安全拦截
│   ├── prompts.py           # 精简 ChatML 提示词与 JSON 解析器
│   ├── cli.py               # `swiftsql` 命令行工具 (`--check`, `--transpile`, `--mcp`)
│   ├── mcp_server.py        # 零额外依赖 stdio MCP 服务 (`swiftsql-mcp`)
│   ├── data_pipeline.py     # 沙箱去脏与 SFT 数据集构建
│   ├── dpo_builder.py       # 基于真实执行结果的 DPO 偏好对构建
│   └── evaluation.py        # SQLite 执行沙箱与评测指标
└── tests/                   # 16 项离线单元测试
```

```bash
PYTHONPATH=src pytest -v
```

---

## 🔗 同系列本地垂直小模型与确定性护栏

| 项目 | 专注领域 | 确定性护栏与核心指标 | 传送门 |
| :--- | :--- | :--- | :--- |
| **SwiftSQL-3B** *(本仓库)* | PostgreSQL / MySQL / SQLite Text-to-SQL | `<2ms` 只读 `sqlglot` 护栏 + MCP（`98.77%` 拒答 F1，`100%` JSON） | [GitHub](https://github.com/2422725977/swift-sql) · [🤗 GGUF](https://huggingface.co/xiain/SwiftSQL-3B-GGUF) |
| **SafeShell-3B-v4** | Linux Bash、DevOps 与 Agent 终端安全 | `<2ms` `bash -n` + ShellCheck + Claude Hook/MCP（`96.0%` 拒答，`98.7%` 洁净） | [GitHub](https://github.com/2422725977/safeshell) · [🤗 GGUF](https://huggingface.co/xiain/SafeShell-3B-v4-GGUF) |
| **SwiftCypher-4B** | Neo4j / Memgraph Text-to-Cypher 与 GraphRAG | `<2ms` AST 与关系方向护栏 + MCP（3B–4B EX `#1` `70.83%` / 中文 `79.17%`） | [GitHub](https://github.com/2422725977/swift-cypher) · [🤗 GGUF](https://huggingface.co/xiain/SwiftCypher-4B-GGUF) |

---

## ⚠️ 使用边界与开源协议

* **最佳适用规模**：中小型业务库（通常 `<= 10` 张表、建表 DDL 在 `4,000` 字符以内）。
* **生产安全建议**：内置 `sqlglot` 只读拦截的同时，生产环境务必为数据库账号配置只读权限。
* **开源协议**：基于 [Apache-2.0](LICENSE) 协议开源。
