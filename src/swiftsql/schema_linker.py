"""Deterministic Schema Linker & Value Indexer for large multi-table SQLite/BIRD DDLs."""

from __future__ import annotations

import re
import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, Iterable, List, Optional, Sequence, Set, Tuple

_STOPWORDS = frozenset({
    "a", "an", "the", "of", "in", "on", "at", "to", "for", "from", "by", "with",
    "and", "or", "not", "is", "are", "was", "were", "be", "been", "being",
    "what", "which", "who", "whom", "whose", "where", "when", "why", "how",
    "many", "much", "more", "most", "less", "least", "all", "any", "each",
    "list", "show", "find", "give", "tell", "get", "count", "average", "avg",
    "sum", "total", "max", "maximum", "min", "minimum", "highest", "lowest",
    "number", "percentage", "rate", "ratio", "between", "than", "that", "this",
    "these", "those", "have", "has", "had", "do", "does", "did", "can", "could",
    "should", "would", "among", "per", "name", "names", "id", "hint", "evidence",
})


@dataclass
class ColumnDef:
    name: str
    raw_type: str
    comment: str = ""
    is_pk: bool = False
    is_fk: bool = False


@dataclass
class ForeignKeyDef:
    columns: List[str]
    ref_table: str
    ref_columns: List[str]


@dataclass
class TableSchema:
    name: str
    columns: List[ColumnDef] = field(default_factory=list)
    primary_keys: List[str] = field(default_factory=list)
    foreign_keys: List[ForeignKeyDef] = field(default_factory=list)


_CREATE_TABLE_RE = re.compile(
    r"CREATE\s+TABLE\s+[`\"\[]?([^`\"\]\s(]+)[`\"\]]?\s*\((.*?)\)\s*;",
    flags=re.IGNORECASE | re.DOTALL,
)
_PK_RE = re.compile(r"^PRIMARY\s+KEY\s*\(([^)]+)\)", flags=re.IGNORECASE)
_FK_RE = re.compile(
    r"^FOREIGN\s+KEY\s*\(([^)]+)\)\s*REFERENCES\s+[`\"\[]?([^`\"\]\s(]+)[`\"\]]?\s*\(([^)]+)\)",
    flags=re.IGNORECASE,
)
_COL_RE = re.compile(
    r"^[`\"\[]?([^`\"\]\s]+)[`\"\]]?\s+([A-Za-z0-9_().,\s]+?)\s*(?:,\s*)?(?:--\s*(.*))?$"
)


def _strip_quotes(ident: str) -> str:
    return ident.strip().strip("`\"[]")


def _split_ident_list(raw: str) -> List[str]:
    return [_strip_quotes(part) for part in raw.split(",") if _strip_quotes(part)]


def _split_top_level_lines(body: str) -> List[str]:
    return [line.strip() for line in body.splitlines() if line.strip()]


def parse_bird_ddl(ddl_text: str) -> List[TableSchema]:
    """Parse BIRD-style `CREATE TABLE` DDL blocks into structured `TableSchema` objects."""
    tables: List[TableSchema] = []
    for match in _CREATE_TABLE_RE.finditer(ddl_text or ""):
        table_name = _strip_quotes(match.group(1))
        body = match.group(2)
        pks: List[str] = []
        fks: List[ForeignKeyDef] = []
        cols: List[ColumnDef] = []

        for line in _split_top_level_lines(body):
            # Strip trailing comma outside inline comment
            code_part = line
            comment = ""
            if "--" in line:
                idx = line.index("--")
                code_part = line[:idx].strip()
                comment = line[idx + 2:].strip()
            code_clean = code_part.rstrip(",").strip()
            if not code_clean:
                continue

            pk_m = _PK_RE.match(code_clean)
            if pk_m:
                pks.extend(_split_ident_list(pk_m.group(1)))
                continue

            fk_m = _FK_RE.match(code_clean)
            if fk_m:
                fks.append(
                    ForeignKeyDef(
                        columns=_split_ident_list(fk_m.group(1)),
                        ref_table=_strip_quotes(fk_m.group(2)),
                        ref_columns=_split_ident_list(fk_m.group(3)),
                    )
                )
                continue

            if re.match(r"^(?:UNIQUE|CHECK|CONSTRAINT)\b", code_clean, flags=re.IGNORECASE):
                continue

            # Column line: first token (possibly backtick-quoted with spaces) + type
            m_quoted = re.match(r"^([`\"\[][^`\"\]]+[`\"\]])\s+(.+)$", code_clean)
            if m_quoted:
                col_name = _strip_quotes(m_quoted.group(1))
                col_type = m_quoted.group(2).strip()
            else:
                parts = code_clean.split(None, 1)
                col_name = _strip_quotes(parts[0])
                col_type = parts[1].strip() if len(parts) > 1 else "TEXT"

            cols.append(ColumnDef(name=col_name, raw_type=col_type, comment=comment))

        pk_set = {c.lower() for c in pks}
        fk_set = {c.lower() for fk in fks for c in fk.columns}
        for col in cols:
            col.is_pk = col.name.lower() in pk_set
            col.is_fk = col.name.lower() in fk_set

        tables.append(
            TableSchema(
                name=table_name,
                columns=cols,
                primary_keys=pks,
                foreign_keys=fks,
            )
        )
    return tables


def _tokenize_identifier(text: str) -> Set[str]:
    """Split camelCase, snake_case, and spaces into lowercase alphanumeric tokens."""
    expanded = re.sub(r"([a-z0-9])([A-Z])", r"\1 \2", text or "")
    expanded = re.sub(r"[_\-./`\"'()\[\],:;]+", " ", expanded)
    return {
        tok.lower()
        for tok in expanded.split()
        if len(tok) >= 2 and tok.lower() not in _STOPWORDS
    }


def _extract_query_terms(question: str, evidence: str = "") -> Tuple[Set[str], List[str]]:
    """Return `(token_set, quoted_or_capitalized_phrases)` from question + evidence."""
    combined = f"{question or ''}\n{evidence or ''}"
    tokens = _tokenize_identifier(combined)

    phrases: List[str] = []
    for m in re.finditer(r"['\"]([^'\"]{1,80})['\"]", combined):
        val = m.group(1).strip()
        if val:
            phrases.append(val)
    # Multi-word capitalized proper nouns or standalone uppercase codes
    for m in re.finditer(r"\b([A-Z][a-zA-Z0-9&\-]+(?:\s+[A-Z][a-zA-Z0-9&\-]+){0,3})\b", combined):
        val = m.group(1).strip()
        if val.lower() not in _STOPWORDS and len(val) >= 2:
            phrases.append(val)
    for m in re.finditer(r"\b([A-Z0-9_]{2,15})\b", combined):
        val = m.group(1).strip()
        if val.lower() not in _STOPWORDS:
            phrases.append(val)

    dedup_phrases: List[str] = []
    seen: Set[str] = set()
    for p in phrases:
        pl = p.lower()
        if pl not in seen:
            seen.add(pl)
            dedup_phrases.append(p)
    return tokens, dedup_phrases


def build_value_index(
    db_path: Path,
    max_distinct_per_col: int = 200,
    max_val_len: int = 80,
) -> Dict[Tuple[str, str], List[str]]:
    """Scan a read-only SQLite database once for low-cardinality string column values."""
    index: Dict[Tuple[str, str], List[str]] = {}
    if not db_path or not Path(db_path).exists():
        return index

    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        tables = [
            row[0]
            for row in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            ).fetchall()
        ]
        for tbl in tables:
            cols_info = conn.execute(f'PRAGMA table_info("{tbl}")').fetchall()
            for col_row in cols_info:
                col_name = str(col_row[1])
                col_type = str(col_row[2] or "").upper()
                if "BLOB" in col_type:
                    continue
                if col_type and not any(t in col_type for t in ("TEXT", "CHAR", "CLOB", "VARCHAR")):
                    continue
                try:
                    rows = conn.execute(
                        f'SELECT DISTINCT "{col_name}" FROM "{tbl}" '
                        f'WHERE "{col_name}" IS NOT NULL AND length(CAST("{col_name}" AS TEXT)) <= ? '
                        f"LIMIT ?",
                        (max_val_len, max_distinct_per_col + 1),
                    ).fetchall()
                except Exception:
                    continue
                if 0 < len(rows) <= max_distinct_per_col:
                    vals = [str(r[0]).strip() for r in rows if str(r[0]).strip()]
                    if vals:
                        index[(tbl, col_name)] = vals
    finally:
        conn.close()
    return index


def _match_values(
    value_index: Optional[Dict[Tuple[str, str], List[str]]],
    question: str,
    evidence: str,
    phrases: Sequence[str],
) -> Dict[Tuple[str, str], List[str]]:
    if not value_index:
        return {}
    haystack = f"{question or ''} {evidence or ''}".lower()
    phrase_lowers = [p.lower() for p in phrases if len(p) >= 2]
    hits: Dict[Tuple[str, str], List[str]] = {}
    for (tbl, col), vals in value_index.items():
        matched: List[str] = []
        for v in vals:
            vl = v.lower()
            if len(vl) == 1:
                if vl in phrase_lowers or re.search(rf"['\"]{re.escape(vl)}['\"]", haystack):
                    matched.append(v)
            elif len(vl) >= 2 and (vl in phrase_lowers or re.search(rf"\b{re.escape(vl)}\b", haystack)):
                matched.append(v)
            if len(matched) >= 3:
                break
        if matched:
            hits[(tbl, col)] = matched
    return hits


def _strip_example_tail(comment: str) -> str:
    if not comment:
        return ""
    cleaned = re.sub(r";?\s*example:\s*\[.*$", "", comment, flags=re.IGNORECASE).strip()
    return cleaned.rstrip(";").strip()


def _format_table(
    table: TableSchema,
    keep_col_names: Set[str],
    comment_mode: str = "full",
    value_hits: Optional[Dict[Tuple[str, str], List[str]]] = None,
    scored_cols: Optional[Set[str]] = None,
) -> str:
    """Render a `CREATE TABLE` DDL block with selected columns and optional comments."""
    lines: List[str] = [f"CREATE TABLE `{table.name}` ("]
    body_lines: List[str] = []

    kept_lower = {c.lower() for c in keep_col_names}
    scored_lower = {c.lower() for c in scored_cols} if scored_cols else set()
    for col in table.columns:
        if col.name.lower() not in kept_lower:
            continue
        comment = col.comment
        is_hit = bool(value_hits and (table.name, col.name) in value_hits)
        if comment_mode == "brief":
            comment = _strip_example_tail(comment)
        elif comment_mode == "selective":
            if col.name.lower() not in scored_lower and not (col.is_pk or col.is_fk or is_hit):
                comment = ""
        elif comment_mode == "selective_brief":
            if col.name.lower() in scored_lower or col.is_pk or col.is_fk or is_hit:
                comment = _strip_example_tail(comment)
            else:
                comment = ""
        elif comment_mode == "none":
            comment = ""

        if is_hit:
            matched_str = ", ".join(repr(v) for v in value_hits[(table.name, col.name)])
            comment = f"{comment}; matched: [{matched_str}]" if comment else f"matched: [{matched_str}]"

        suffix = f" -- {comment}" if comment else ""
        body_lines.append(f"    `{col.name}` {col.raw_type},@@{suffix}")

    if table.primary_keys:
        pk_cols = ", ".join(f"`{c}`" for c in table.primary_keys if c.lower() in kept_lower)
        if pk_cols:
            body_lines.append(f"    PRIMARY KEY ({pk_cols}),@@")

    for fk in table.foreign_keys:
        if all(c.lower() in kept_lower for c in fk.columns):
            src = ", ".join(f"`{c}`" for c in fk.columns)
            dst = ", ".join(f"`{c}`" for c in fk.ref_columns)
            body_lines.append(f"    FOREIGN KEY ({src}) REFERENCES `{fk.ref_table}` ({dst}),@@")

    # Remove trailing comma on the final DDL element while keeping any comment
    if body_lines:
        last = body_lines[-1]
        body_lines[-1] = last.replace(",@@", "", 1)
    body_lines = [bl.replace(",@@", ",") for bl in body_lines]
    lines.extend(body_lines)
    lines.append(");")
    return "\n".join(lines)


def compact_full_ddl(ddl_text: str) -> str:
    """Render 100% of tables, columns, PKs, and FKs with verbose comments stripped."""
    tables = parse_bird_ddl(ddl_text)
    if not tables:
        return ddl_text.strip()
    blocks = [
        _format_table(t, {c.name for c in t.columns}, comment_mode="none")
        for t in tables
    ]
    return "\n\n".join(blocks)


def link_schema(
    ddl_text: str,
    question: str,
    evidence: str = "",
    db_path: Optional[Path] = None,
    value_index: Optional[Dict[Tuple[str, str], List[str]]] = None,
    max_chars: int = 9000,
) -> str:
    """Deterministically link and compact large DDLs to fit within `max_chars` without dropping columns unnecessarily.

    - Returns `ddl_text` unchanged (except appending any live value-match hints if short) when
      already <= `max_chars`.
    - Keeps 100% of tables and columns first via `full` -> `selective` -> `selective_brief` ->
      `none` comment stripping before pruning columns on extreme schemas.
    """
    tables = parse_bird_ddl(ddl_text)
    if not tables:
        return ddl_text[:max_chars]

    if value_index is None and db_path is not None:
        value_index = build_value_index(db_path)

    q_tokens, phrases = _extract_query_terms(question, evidence)
    val_hits = _match_values(value_index, question, evidence, phrases)

    if len(ddl_text) <= max_chars and not val_hits:
        return ddl_text

    # Score every (table, column)
    table_scores: Dict[str, float] = {}
    col_scores: Dict[Tuple[str, str], float] = {}
    for tbl in tables:
        t_toks = _tokenize_identifier(tbl.name)
        t_overlap = len(t_toks & q_tokens)
        best_col_score = 0.0
        for col in tbl.columns:
            c_toks = _tokenize_identifier(col.name)
            desc_toks = _tokenize_identifier(_strip_example_tail(col.comment))
            score = 0.0
            score += 3.0 * len(c_toks & q_tokens)
            score += 1.5 * len(desc_toks & q_tokens)
            score += 1.0 * t_overlap
            col_lower = col.name.lower()
            for p in phrases:
                pl = p.lower()
                if pl in col_lower or col_lower in pl:
                    score += 3.5
                elif col.comment and pl in col.comment.lower():
                    score += 2.5
            if (tbl.name, col.name) in val_hits:
                score += 6.0
            if col.is_pk or col.is_fk:
                score += 0.5
            col_scores[(tbl.name, col.name)] = score
            if score > best_col_score:
                best_col_score = score
        table_scores[tbl.name] = best_col_score + 2.0 * t_overlap

    # Fast path: keep 100% of tables & columns using selective comment stripping before pruning
    scored_by_table: Dict[str, Set[str]] = {
        t.name: {
            c.name
            for c in t.columns
            if col_scores.get((t.name, c.name), 0.0) > 0.5 or (t.name, c.name) in val_hits
        }
        for t in tables
    }
    for mode in ("full", "selective", "selective_brief", "brief", "none"):
        rendered = "\n\n".join(
            _format_table(
                t,
                {c.name for c in t.columns},
                comment_mode=mode,
                value_hits=val_hits,
                scored_cols=scored_by_table[t.name],
            )
            for t in tables
        )
        if len(rendered) <= max_chars:
            return rendered

    # Select relevant tables + 1-hop FK bridge tables
    table_by_lower = {t.name.lower(): t for t in tables}
    active_tables: Set[str] = {
        t.name for t in tables if table_scores.get(t.name, 0.0) >= 1.5
    }
    if not active_tables:
        ranked = sorted(tables, key=lambda t: table_scores.get(t.name, 0.0), reverse=True)
        active_tables = {t.name for t in ranked[: min(4, len(ranked))]}

    # Expand 1-hop FK neighbors so multi-table JOINs stay connected
    neighbors: Set[str] = set(active_tables)
    for tbl in tables:
        for fk in tbl.foreign_keys:
            ref_tbl = table_by_lower.get(fk.ref_table.lower())
            if ref_tbl is None:
                continue
            if tbl.name in active_tables or ref_tbl.name in active_tables:
                neighbors.add(tbl.name)
                neighbors.add(ref_tbl.name)
    active_tables = neighbors

    # Also keep any remaining tables if budget allows; iteratively trim columns on large tables
    ordered_tables = [t for t in tables if t.name in active_tables]
    if len(ordered_tables) < len(tables):
        # Include remaining tables sorted by score if needed; we first test keeping all tables with top-k cols
        pass

    def _select_cols(tbl: TableSchema, top_k: int) -> Set[str]:
        must_keep = {c.name for c in tbl.columns if c.is_pk or c.is_fk or (tbl.name, c.name) in val_hits}
        # Also keep FK referenced columns when another table points here
        for other in tables:
            for fk in other.foreign_keys:
                if fk.ref_table.lower() == tbl.name.lower():
                    must_keep.update(fk.ref_columns)
        ranked_cols = sorted(
            tbl.columns,
            key=lambda c: col_scores.get((tbl.name, c.name), 0.0),
            reverse=True,
        )
        chosen = set(must_keep)
        for c in ranked_cols:
            if len(chosen) >= max(top_k, len(must_keep)) and col_scores.get((tbl.name, c.name), 0.0) <= 0.0:
                break
            chosen.add(c.name)
            if len(chosen) >= top_k and col_scores.get((tbl.name, c.name), 0.0) < 1.5:
                break
        return chosen

    for top_k, mode in ((22, "brief"), (16, "brief"), (14, "none"), (10, "none"), (8, "none")):
        rendered = "\n\n".join(
            _format_table(t, _select_cols(t, top_k), comment_mode=mode, value_hits=val_hits)
            for t in ordered_tables
        )
        if len(rendered) <= max_chars:
            return rendered

    # Last-resort compact render keeping top-scoring active tables within budget
    ranked_active = sorted(ordered_tables, key=lambda t: table_scores.get(t.name, 0.0), reverse=True)
    kept_blocks: List[str] = []
    used = 0
    for t in ranked_active:
        blk = _format_table(t, _select_cols(t, 8), comment_mode="none", value_hits=val_hits)
        if used + len(blk) + 2 <= max_chars or not kept_blocks:
            kept_blocks.append(blk)
            used += len(blk) + 2
    return "\n\n".join(kept_blocks)[:max_chars]
