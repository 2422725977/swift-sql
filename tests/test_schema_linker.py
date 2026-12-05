"""Unit tests for deterministic BIRD schema linking and DDL parsing."""

from pathlib import Path
import sqlite3

from swiftsql.schema_linker import (
    build_value_index,
    compact_full_ddl,
    link_schema,
    parse_bird_ddl,
)

SAMPLE_LARGE_DDL = """
CREATE TABLE `schools` (
    `CDSCode` TEXT, -- County-District-School code; example: ['01100170109835']
    `School` TEXT, -- School name; example: ['Alameda High']
    `County` TEXT, -- County name; example: ['Alameda', 'Los Angeles']
    `Zip` TEXT, -- Zip code; example: ['94501']
    `OpenDate` TEXT, -- Open date; example: ['1980-07-01']
    `ClosedDate` TEXT, -- Closed date; example: ['2010-06-30']
    `StatusType` TEXT, -- Status; example: ['Active']
    `FundingType` TEXT, -- Funding; example: ['Locally funded']
    `Latitude` REAL, -- Latitude; example: [37.76]
    `Longitude` REAL, -- Longitude; example: [-122.24]
    PRIMARY KEY (`CDSCode`)
);

CREATE TABLE `satscores` (
    `cds` TEXT, -- CDS code; example: ['01100170109835']
    `rtype` TEXT, -- Record type; example: ['S', 'D']
    `sname` TEXT, -- School name; example: ['Alameda High']
    `NumTstTakr` INTEGER, -- Number of test takers; example: [150]
    `AvgScrRead` INTEGER, -- Average reading score; example: [520]
    `AvgScrMath` INTEGER, -- Average math score; example: [540]
    `AvgScrWrite` INTEGER, -- Average writing score; example: [515]
    `NumGE1500` INTEGER, -- Test takers scoring >= 1500; example: [70]
    PRIMARY KEY (`cds`),
    FOREIGN KEY (`cds`) REFERENCES `schools` (`CDSCode`)
);

CREATE TABLE `unrelated_audit_log` (
    `audit_id` INTEGER, -- Audit log ID; example: [1]
    `payload_a` TEXT, -- Internal audit blob A; example: ['x']
    `payload_b` TEXT, -- Internal audit blob B; example: ['y']
    `payload_c` TEXT, -- Internal audit blob C; example: ['z']
    `payload_d` TEXT, -- Internal audit blob D; example: ['w']
    PRIMARY KEY (`audit_id`)
);
""".strip()


def test_parse_bird_ddl_extracts_tables_pks_and_fks():
    tables = parse_bird_ddl(SAMPLE_LARGE_DDL)
    assert [t.name for t in tables] == ["schools", "satscores", "unrelated_audit_log"]
    sat = tables[1]
    assert sat.primary_keys == ["cds"]
    assert len(sat.foreign_keys) == 1
    assert sat.foreign_keys[0].ref_table == "schools"
    assert any(c.name == "cds" and c.is_pk and c.is_fk for c in sat.columns)


def test_link_schema_passthrough_when_under_budget():
    small_ddl = "CREATE TABLE `users` (\n    `id` INTEGER,\n    PRIMARY KEY (`id`)\n);"
    out = link_schema(small_ddl, "Count users", max_chars=5000)
    assert out == small_ddl


def test_link_schema_prunes_to_budget_while_preserving_fk_and_relevant_cols():
    out = link_schema(
        SAMPLE_LARGE_DDL,
        question="Which schools in Alameda County have the highest average math score?",
        evidence="Average math score refers to AvgScrMath.",
        max_chars=950,
    )
    assert len(out) <= 950
    assert "`schools`" in out
    assert "`satscores`" in out
    assert "`CDSCode`" in out
    assert "`cds`" in out
    assert "`AvgScrMath`" in out
    assert "FOREIGN KEY (`cds`) REFERENCES `schools` (`CDSCode`)" in out


def test_compact_full_ddl_keeps_all_columns_without_comments():
    compact = compact_full_ddl(SAMPLE_LARGE_DDL)
    assert "--" not in compact
    assert "`unrelated_audit_log`" in compact
    assert "`AvgScrMath`" in compact
    assert "`Latitude`" in compact


def test_build_value_index_and_match(tmp_path: Path):
    db_file = tmp_path / "mini.sqlite"
    conn = sqlite3.connect(db_file)
    conn.execute("CREATE TABLE schools (CDSCode TEXT PRIMARY KEY, County TEXT)")
    conn.execute("INSERT INTO schools VALUES ('001', 'Alameda')")
    conn.execute("INSERT INTO schools VALUES ('002', 'Fresno')")
    conn.commit()
    conn.close()

    idx = build_value_index(db_file)
    assert ("schools", "County") in idx
    assert "Alameda" in idx[("schools", "County")]
    out = link_schema(
        SAMPLE_LARGE_DDL,
        question="List schools in Alameda.",
        value_index=idx,
        max_chars=6200,
    )
    assert "matched: ['Alameda']" in out


def test_selective_comment_keeping_retains_all_columns_under_budget():
    # Budget smaller than full DDL (~1660 chars) so selective comment keeping activates
    out = link_schema(
        SAMPLE_LARGE_DDL,
        question="What is the average math score for Alameda schools?",
        evidence="Average math score refers to AvgScrMath.",
        max_chars=1450,
    )
    assert len(out) <= 1450
    # 100% of columns retained (including unrelated_audit_log and Latitude)
    assert "`Latitude`" in out
    assert "`payload_d`" in out
    assert "`AvgScrMath`" in out
    # Relevant scored column keeps its description while irrelevant audit blob comments are stripped
    assert "Average math score" in out
    assert "Internal audit blob D" not in out
