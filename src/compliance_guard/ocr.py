from __future__ import annotations

from functools import lru_cache
from pathlib import Path
from difflib import SequenceMatcher
from statistics import median

from PIL import Image, ImageDraw, ImageFont

FONT = Path("C:/Windows/Fonts/arial.ttf")

GAP_RATIO = 0.8
GLUE = set("@._-/:")


@lru_cache(maxsize=1)
def _engine():
    from rapidocr_onnxruntime import RapidOCR

    return RapidOCR()


def _rect(points) -> tuple[float, float, float, float]:
    xs, ys = [p[0] for p in points], [p[1] for p in points]
    return min(xs), min(ys), max(xs), max(ys)


def respace(text: str, boxes: list) -> tuple[str, list[tuple[float, float, float, float]]]:
    rects = [_rect(box) for box in boxes]
    widths = [r[2] - r[0] for r, ch in zip(rects, text) if not ch.isspace()]
    if not widths:
        return text, rects
    unit = median(widths)
    out_text, out_rects = [], []
    for index, (char, rect) in enumerate(zip(text, rects)):
        if index and not char.isspace() and not text[index - 1].isspace() and not {char, text[index - 1]} & GLUE:
            previous = rects[index - 1]
            camel = text[index - 1].islower() and char.isupper()
            if camel or rect[0] - previous[2] > unit * GAP_RATIO:
                out_text.append(" ")
                out_rects.append((previous[2], rect[1], rect[0], rect[3]))
        out_text.append(char)
        out_rects.append(rect)
    return "".join(out_text), out_rects


def _ocr_items(source, top: float = 0) -> list:
    result, _ = _engine()(source, return_word_box=True)
    items = []
    for item in result or []:
        shift = lambda points: [[p[0], p[1] + top] for p in points]
        boxes = [shift(b) for b in item[3]] if len(item) > 3 and item[3] else None
        items.append((shift(item[0]), item[1], boxes))
    return items


def _ink_bands(gray, min_height: int = 8) -> list[tuple[int, int, int, int]]:
    import numpy as np

    ink = gray < 128
    rows = ink.any(axis=1)
    bands, start = [], None
    for y, has_ink in enumerate(list(rows) + [False]):
        if has_ink and start is None:
            start = y
        elif not has_ink and start is not None:
            if y - start >= min_height:
                cols = np.where(ink[start:y].any(axis=0))[0]
                bands.append((int(cols[0]), start, int(cols[-1]) + 1, y))
            start = None
    return bands


def _recover_missed(gray_tile, rgb_tile, items, top: float) -> list:
    found = []
    heights = sorted(_rect(p)[3] - _rect(p)[1] for p, _, _ in items)
    limit = heights[len(heights) // 2] * 2.5 if heights else 90
    for left, y0, right, y1 in _ink_bands(gray_tile):
        if y1 - y0 > limit or right - left < 20:
            continue
        band_top, band_bottom = y0 + top, y1 + top
        covered = any(min(band_bottom, _rect(p)[3]) - max(band_top, _rect(p)[1]) > (y1 - y0) * 0.5 for p, _, _ in items)
        if covered:
            continue
        pad = 4
        crop = rgb_tile[max(0, y0 - pad):y1 + pad, max(0, left - pad):right + pad]
        result, _ = _engine()(crop, use_det=False, use_cls=False)
        text = (result[0][0] if result else "").rstrip()
        if text and result[0][1] > 0.5:
            points = [[left, band_top], [right, band_top], [right, band_bottom], [left, band_bottom]]
            found.append((points, text, None))
    return found


def _tiles(image) -> list[tuple[int, int]]:
    cuts = image.info.get("page_breaks") or []
    edges = [0, *cuts, image.height]
    tiles = []
    for start, end in zip(edges, edges[1:]):
        step = 700
        for top in range(start, end, step):
            tiles.append((top, min(end, top + step + 60)))
    return tiles


def image_lines(source) -> list[tuple[str, list[tuple[float, float, float, float]]]]:
    import numpy as np
    from PIL import Image

    image = Image.open(source) if isinstance(source, (str, Path)) else source
    rgb = image.convert("RGB")
    rgb.info.update(image.info)
    items = []
    for top, bottom in _tiles(rgb):
        tile = np.asarray(rgb.crop((0, top, rgb.width, bottom)))
        tile_items = []
        for item in _ocr_items(tile, top):
            if not any(abs(item[0][0][1] - other[0][0][1]) < 14 and abs(item[0][0][0] - other[0][0][0]) < 14 for other in items):
                tile_items.append(item)
        gray = np.asarray(rgb.crop((0, top, rgb.width, bottom)).convert("L"))
        tile_items += _recover_missed(gray, tile, tile_items, top)
        items += tile_items
    ordered = sorted(items, key=lambda item: (round(item[0][0][1] / 15), item[0][0][0]))
    lines = []
    for points, text, boxes in ordered:
        if boxes and len(boxes) == len(text):
            lines.append(respace(text, boxes))
        else:
            left, top, right, bottom = _rect(points)
            step = (right - left) / max(len(text), 1)
            lines.append((text, [(left + i * step, top, left + (i + 1) * step, bottom) for i in range(len(text))]))
    return lines


def image_to_text(path: str) -> str:
    output: list[str] = []
    previous_bottom = None
    previous_top = None
    for text, rects in image_lines(str(path)):
        if not rects:
            continue
        top, bottom = min(r[1] for r in rects), max(r[3] for r in rects)
        if previous_top is not None and abs(top - previous_top) < (bottom - top) * 0.6 and output and \
                SequenceMatcher(None, text.replace(" ", ""), output[-1].replace(" ", "")).ratio() > 0.8:
            continue
        previous_top = top
        if previous_bottom is not None and top - previous_bottom > (bottom - top) * 0.9:
            output.append("")
        output.append(text)
        previous_bottom = bottom
    return "\n".join(output)


def wrap(text: str, font: ImageFont.FreeTypeFont, width: int, draw: ImageDraw.ImageDraw) -> list[str]:
    lines, current = [], ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if draw.textlength(candidate, font=font) <= width:
            current = candidate
        else:
            lines.append(current)
            current = word
    if current:
        lines.append(current)
    return lines


def render_document(text: str, path: Path, width: int = 1240) -> Path:
    font = ImageFont.truetype(str(FONT), 26)
    title_font = ImageFont.truetype(str(FONT), 34)
    probe = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    blocks = [(title_font if index == 0 else font, wrap(paragraph, title_font if index == 0 else font, width - 160, probe))
              for index, paragraph in enumerate(text.split("\n\n"))]
    height = 120 + sum(len(lines) * 38 + 34 for _, lines in blocks)
    image = Image.new("RGB", (width, height), "white")
    draw = ImageDraw.Draw(image)
    y = 70
    for block_font, lines in blocks:
        for line in lines:
            draw.text((80, y), line, fill="black", font=block_font)
            y += 38
        y += 34
    path.parent.mkdir(parents=True, exist_ok=True)
    image.save(path)
    return path
