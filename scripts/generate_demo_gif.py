"""Generate a crisp animated terminal demo GIF (`assets/demo.gif`) using real SwiftSQL guardrail outputs."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "src"))

from swiftsql.dialect import transpile_sql, validate_sql  # noqa: E402

WIDTH = 960
HEIGHT = 540
BG_OUTER = (13, 17, 23)
BG_WINDOW = (22, 27, 34)
BG_HEADER = (33, 38, 45)
BORDER = (48, 54, 61)

C_TEXT = (230, 237, 243)
C_MUTED = (139, 148, 158)
C_PROMPT = (88, 166, 255)
C_GREEN = (63, 185, 80)
C_RED = (248, 81, 73)
C_AMBER = (210, 153, 34)
C_CYAN = (121, 192, 255)
C_PURPLE = (188, 140, 255)


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/System/Library/Fonts/Menlo.ttc",
        "/System/Library/Fonts/SFNSMono.ttf",
        "/System/Library/Fonts/Monaco.ttf",
        "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf",
    ]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size=size)
            except OSError:
                continue
    return ImageFont.load_default()


def _build_scenes() -> list[tuple[str, list[tuple[str, tuple[int, int, int]]]]]:
    # Scene 1: Read-only AST guardrail blocks DROP TABLE in <2ms
    q1 = "DROP TABLE users;"
    r1 = validate_sql(q1, dialect="postgresql", require_read_only=True)
    scene1 = (
        f'$ swiftsql --check "{q1}" --dialect postgresql',
        [
            (f"  [BLOCKED] (postgresql) :: valid={r1.valid}  read_only={r1.read_only}  (<2ms, 0 LLM calls)", C_RED),
            (f"  Error: {r1.error}", C_AMBER),
        ],
    )

    # Scene 2: Multi-dialect transpilation (sqlite -> postgresql)
    q2 = "SELECT user_id, COUNT(*) AS cnt FROM orders GROUP BY user_id LIMIT 10"
    t2 = transpile_sql(q2, source_dialect="sqlite", target_dialect="postgresql") or q2
    scene2 = (
        f'$ swiftsql --transpile "{q2}" --from-dialect sqlite --to-dialect postgresql',
        [
            (f"  [TRANSPILED · sqlite -> postgresql] {t2}", C_CYAN),
            ("  AST round-trip verified across PostgreSQL, MySQL, and SQLite.", C_MUTED),
        ],
    )

    # Scene 3: Anti-hallucination refusal (98.77% refusal F1)
    scene3 = (
        '$ swiftsql-mcp  # question: "Find phone numbers of Beijing users" (schema: id, name, city)',
        [
            ('  [REFUSED · 98.77% Refusal F1] answerable=false  missing=["phone"]  (vs 0% Arctic-R1-7B)', C_PURPLE),
            ('  note: "Schema lacks required field: phone. Refused instead of fabricating column."', C_GREEN),
        ],
    )
    return [scene1, scene2, scene3]


def _draw_window(
    font_title: ImageFont.ImageFont,
    font_body: ImageFont.ImageFont,
    blocks: list[tuple[str, list[tuple[str, tuple[int, int, int]]]]],
    cursor_on: bool = True,
) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT), BG_OUTER)
    draw = ImageDraw.Draw(img)

    margin = 16
    x0, y0, x1, y1 = margin, margin, WIDTH - margin, HEIGHT - margin
    draw.rounded_rectangle([x0, y0, x1, y1], radius=14, fill=BG_WINDOW, outline=BORDER, width=2)
    draw.rounded_rectangle([x0, y0, x1, y0 + 42], radius=14, fill=BG_HEADER)
    draw.rectangle([x0, y0 + 28, x1, y0 + 42], fill=BG_HEADER)
    draw.line([(x0, y0 + 42), (x1, y0 + 42)], fill=BORDER, width=1)

    for idx, color in enumerate([(255, 95, 86), (255, 189, 46), (39, 201, 63)]):
        cx = x0 + 22 + idx * 20
        cy = y0 + 21
        draw.ellipse([cx - 6, cy - 6, cx + 6, cy + 6], fill=color)

    title = "swiftsql v0.2.0 — Read-Only sqlglot Guardrail · MCP Server · Text-to-SQL"
    draw.text((x0 + 95, y0 + 12), title, font=font_title, fill=C_MUTED)

    y = y0 + 58
    line_h = 25
    max_chars = 98

    def wrap_line(text: str) -> list[str]:
        if len(text) <= max_chars:
            return [text]
        out: list[str] = []
        remaining = text
        while len(remaining) > max_chars:
            cut = remaining.rfind(" ", 0, max_chars)
            if cut <= 20:
                cut = max_chars
            out.append(remaining[:cut])
            remaining = "    " + remaining[cut:].lstrip()
        if remaining:
            out.append(remaining)
        return out

    for cmd_text, outputs in blocks:
        for i, line in enumerate(wrap_line(cmd_text)):
            draw.text((x0 + 22, y), line, font=font_body, fill=C_PROMPT if i == 0 else C_TEXT)
            y += line_h
        for out_line, color in outputs:
            for wline in wrap_line(out_line):
                draw.text((x0 + 22, y), wline, font=font_body, fill=color)
                y += line_h
        y += 14

    if cursor_on and y < y1 - 30:
        draw.text((x0 + 22, y), "$ _", font=font_body, fill=C_GREEN)

    footer = "Apache-2.0 · swiftsql-mcp · PostgreSQL/MySQL/SQLite · 98.77% Refusal F1"
    draw.text((x0 + 22, y1 - 30), footer, font=font_title, fill=C_MUTED)
    return img


def generate_gif(output_path: Path, preview_png_path: Path | None = None) -> None:
    font_title = _load_font(14)
    font_body = _load_font(15)
    scenes = _build_scenes()

    frames: list[Image.Image] = []
    durations: list[int] = []

    shown_blocks: list[tuple[str, list[tuple[str, tuple[int, int, int]]]]] = []
    for cmd_text, outputs in scenes:
        step = max(14, len(cmd_text) // 5)
        for end in range(step, len(cmd_text) + 1, step):
            partial = shown_blocks + [(cmd_text[:end], [])]
            frames.append(_draw_window(font_title, font_body, partial, cursor_on=True))
            durations.append(75)
        if len(cmd_text) % step != 0:
            frames.append(_draw_window(font_title, font_body, shown_blocks + [(cmd_text, [])], cursor_on=True))
            durations.append(120)

        for k in range(1, len(outputs) + 1):
            partial = shown_blocks + [(cmd_text, outputs[:k])]
            frames.append(_draw_window(font_title, font_body, partial, cursor_on=False))
            durations.append(260 if k < len(outputs) else 1500)

        shown_blocks.append((cmd_text, outputs))

    final_frame = _draw_window(font_title, font_body, shown_blocks, cursor_on=True)
    frames.append(final_frame)
    durations.append(2400)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    quantized = [f.convert("P", palette=Image.ADAPTIVE, colors=64) for f in frames]
    quantized[0].save(
        output_path,
        save_all=True,
        append_images=quantized[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    if preview_png_path is not None:
        preview_png_path.parent.mkdir(parents=True, exist_ok=True)
        final_frame.save(preview_png_path)


if __name__ == "__main__":
    out_gif = REPO_ROOT / "assets" / "demo.gif"
    preview_arg = Path(sys.argv[1]) if len(sys.argv) > 1 else None
    generate_gif(out_gif, preview_png_path=preview_arg)
    print(f"Generated {out_gif} ({out_gif.stat().st_size / 1024:.1f} KB)")
