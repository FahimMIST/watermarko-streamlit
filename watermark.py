import io
import json
from dataclasses import dataclass, asdict
from typing import Dict, Any, Optional

from reportlab.pdfgen import canvas
from pypdf import PdfReader, PdfWriter


@dataclass
class WatermarkStyle:
    text: str = "CONFIDENTIAL"
    font_name: str = "Helvetica"
    font_size: int = 40
    opacity: float = 0.15  # 0..1
    angle: float = 45.0    # degrees
    gap_x: float = 120.0   # distance between repeats (points)
    gap_y: float = 120.0
    margin_left: float = 40.0
    margin_right: float = 40.0
    margin_top: float = 40.0
    margin_bottom: float = 40.0
    color_hex: str = "#000000"

    @classmethod
    def from_dict(cls, data: Dict[str, Any], base: Optional["WatermarkStyle"] = None) -> "WatermarkStyle":
        """
        Create style from dict, optionally overriding a base style.
        Only keys that exist on WatermarkStyle are applied.
        """
        if base is None:
            base = cls()
        merged = asdict(base)
        for k, v in data.items():
            if k in merged:
                merged[k] = v
        return cls(**merged)


def hex_to_rgb01(hex_color: str):
    """Convert #RRGGBB to (r, g, b) in 0..1 range."""
    hex_color = hex_color.strip()
    if hex_color.startswith("#"):
        hex_color = hex_color[1:]
    if len(hex_color) != 6:
        # default to black
        return 0, 0, 0
    r = int(hex_color[0:2], 16) / 255.0
    g = int(hex_color[2:4], 16) / 255.0
    b = int(hex_color[4:6], 16) / 255.0
    return r, g, b


def create_watermark_page(
    page_width: float,
    page_height: float,
    style: WatermarkStyle,
) -> bytes:
    """
    Create a single-page PDF (as bytes) that contains a tiled watermark
    according to the given style, matching the target page size.
    """
    buffer = io.BytesIO()
    c = canvas.Canvas(buffer, pagesize=(page_width, page_height))

    # drawable area after margins
    left = style.margin_left
    right = page_width - style.margin_right
    bottom = style.margin_bottom
    top = page_height - style.margin_top

    r, g, b = hex_to_rgb01(style.color_hex)
    c.setFillColorRGB(r, g, b)
    try:
        # transparency (may be ignored by very old viewers)
        c.setFillAlpha(style.opacity)
    except Exception:
        # Some older reportlab versions may not support alpha
        pass

    c.setFont(style.font_name, style.font_size)

    # Tile text across a grid in the drawable area
    x = left
    while x <= right:
        y = bottom
        while y <= top:
            c.saveState()
            c.translate(x, y)
            c.rotate(style.angle)
            c.drawCentredString(0, 0, style.text)
            c.restoreState()
            y += style.gap_y
        x += style.gap_x

    c.showPage()
    c.save()
    buffer.seek(0)
    return buffer.read()


def parse_style_overrides(json_str: str, base_style: WatermarkStyle) -> Dict[str, WatermarkStyle]:
    """
    Parse per-page style overrides from JSON.

    Expected format:
    {
      "default": { "opacity": 0.1 },
      "1": { "text": "DRAFT" },
      "3": { "color_hex": "#FF0000", "opacity": 0.2 }
    }

    Keys:
      - "default" : optional global override (applies to all pages unless a page-specific style exists)
      - "1", "2", "3", ... : page numbers as strings
    """
    if not json_str.strip():
        return {}
    try:
        raw = json.loads(json_str)
        if not isinstance(raw, dict):
            return {}
    except Exception:
        # If invalid JSON, ignore overrides
        return {}

    result: Dict[str, WatermarkStyle] = {}
    for key, val in raw.items():
        if not isinstance(val, dict):
            continue
        style = WatermarkStyle.from_dict(val, base=base_style)
        result[str(key)] = style
    return result


def apply_watermark(
    pdf_bytes: bytes,
    global_style: WatermarkStyle,
    overrides_json: str = "",
) -> bytes:
    """
    Apply watermarks to each page of the PDF.

    - global_style: base style for all pages
    - overrides_json: optional JSON that can define:
        * "default": override applied to all pages
        * "1", "2", "3", ...: per-page overrides (1-based index)

    Returns: New PDF as bytes.
    """
    reader = PdfReader(io.BytesIO(pdf_bytes))
    writer = PdfWriter()

    overrides = parse_style_overrides(overrides_json, global_style)
    default_override = overrides.get("default")

    for i, page in enumerate(reader.pages):
        page_width = float(page.mediabox.width)
        page_height = float(page.mediabox.height)

        # Decide style for this page (1-based page index)
        page_key = str(i + 1)
        style = overrides.get(page_key, default_override or global_style)

        # Create watermark page and merge
        wm_pdf_bytes = create_watermark_page(page_width, page_height, style)
        wm_reader = PdfReader(io.BytesIO(wm_pdf_bytes))
        wm_page = wm_reader.pages[0]

        # This merges the watermark "on top" of existing content.
        # Fine-grained z-order (behind images only) is complex in raw PDF.
        page.merge_page(wm_page)

        writer.add_page(page)

    out_buffer = io.BytesIO()
    writer.write(out_buffer)
    out_buffer.seek(0)
    return out_buffer.read()