"""Safe SVG diagram detection, prompt building, sanitization, and fallback generation."""

from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET

MAX_SVG_BYTES = 45_000

_SVG_NS = "http://www.w3.org/2000/svg"
ET.register_namespace("", _SVG_NS)

_ALLOWED_TAGS = frozenset(
    {
        "svg",
        "g",
        "rect",
        "circle",
        "ellipse",
        "line",
        "polyline",
        "polygon",
        "path",
        "text",
        "tspan",
        "defs",
        "marker",
        "lineargradient",
        "radialgradient",
        "stop",
        "title",
        "desc",
    }
)

_ALLOWED_ATTRS = frozenset(
    {
        "id",
        "xmlns",
        "viewbox",
        "width",
        "height",
        "x",
        "y",
        "x1",
        "y1",
        "x2",
        "y2",
        "cx",
        "cy",
        "r",
        "rx",
        "ry",
        "dx",
        "dy",
        "d",
        "points",
        "fill",
        "fill-opacity",
        "fill-rule",
        "stroke",
        "stroke-width",
        "stroke-linecap",
        "stroke-linejoin",
        "stroke-dasharray",
        "stroke-opacity",
        "opacity",
        "font-family",
        "font-size",
        "font-weight",
        "font-style",
        "text-anchor",
        "dominant-baseline",
        "alignment-baseline",
        "letter-spacing",
        "transform",
        "marker-start",
        "marker-mid",
        "marker-end",
        "markerwidth",
        "markerheight",
        "refx",
        "refy",
        "orient",
        "markerunits",
        "offset",
        "stop-color",
        "stop-opacity",
        "gradientunits",
        "gradienttransform",
        "spreadmethod",
        "preserveaspectratio",
    }
)

_ATTR_CANONICAL_NAMES = {
    "viewbox": "viewBox",
    "markerwidth": "markerWidth",
    "markerheight": "markerHeight",
    "refx": "refX",
    "refy": "refY",
    "markerunits": "markerUnits",
    "gradientunits": "gradientUnits",
    "gradienttransform": "gradientTransform",
    "spreadmethod": "spreadMethod",
    "preserveaspectratio": "preserveAspectRatio",
}

_TAG_CANONICAL_NAMES = {
    "lineargradient": "linearGradient",
    "radialgradient": "radialGradient",
}

_FORBIDDEN_VALUE_RE = re.compile(
    r"(?:javascript:|vbscript:|data:|https?:|file:|@import|expression\s*\()",
    re.IGNORECASE,
)
_URL_FUNC_RE = re.compile(r"url\s*\(\s*([^)]+)\)", re.IGNORECASE)
_SVG_BLOCK_RE = re.compile(r"<svg\b[^>]*>.*?</svg>", re.IGNORECASE | re.DOTALL)
_FENCED_BLOCK_RE = re.compile(r"```(?:svg|xml|html)?\s*(<svg\b[^>]*>.*?</svg>)\s*```", re.IGNORECASE | re.DOTALL)
_LIVE_CANVAS_RE = re.compile(
    r"\b(?:whiteboard|paint|canvas|drawing\s+app|sketchbook|on\s+(?:the|my)\s+screen|open\s+\w+\s+and\s+draw)\b",
    re.IGNORECASE,
)
_DIAGRAM_REQUEST_RE = re.compile(
    r"\b(?:"
    r"(?:draw|create|generate|make|build|design|sketch|render|show)\s+(?:me\s+)?(?:a|an|the)?\s*"
    r"(?:[a-z0-9-]+\s+){0,3}"
    r"(?:diagram|flowchart|flow\s+chart|architecture|mind\s*map|block\s+diagram|sequence\s+diagram|"
    r"org\s+chart|er\s+diagram|state\s+diagram|chart|infographic|svg)"
    r"|diagram\s+(?:of|for|showing|about)"
    r"|flowchart\s+(?:of|for|showing|about)"
    r")\b",
    re.IGNORECASE,
)


def is_diagram_request(text: str) -> bool:
    """Return True when the user asks Quadris to generate an in-chat vector diagram."""
    cleaned = text.strip()
    if not cleaned:
        return False
    if _LIVE_CANVAS_RE.search(cleaned):
        return False
    return bool(_DIAGRAM_REQUEST_RE.search(cleaned))


def _local_tag_name(tag: str) -> str:
    if "}" in tag:
        return tag.rsplit("}", 1)[-1].lower()
    return tag.lower()


def _is_safe_attr_value(value: str) -> bool:
    if _FORBIDDEN_VALUE_RE.search(value):
        return False
    for match in _URL_FUNC_RE.finditer(value):
        inner = match.group(1).strip().strip("'\"")
        if not inner.startswith("#") or len(inner) < 2:
            return False
    return True


def _sanitize_element(node: ET.Element) -> ET.Element | None:
    local = _local_tag_name(node.tag)
    if local not in _ALLOWED_TAGS:
        return None
    clean_tag = _TAG_CANONICAL_NAMES.get(local, local)
    clean_attrs: dict[str, str] = {}
    for raw_key, raw_val in node.attrib.items():
        attr_local = _local_tag_name(raw_key)
        if attr_local.startswith("on") or attr_local not in _ALLOWED_ATTRS:
            continue
        val_str = str(raw_val).strip()
        if not _is_safe_attr_value(val_str):
            continue
        clean_key = _ATTR_CANONICAL_NAMES.get(attr_local, attr_local)
        clean_attrs[clean_key] = val_str

    new_el = ET.Element(clean_tag, clean_attrs)
    if node.text:
        new_el.text = node.text
    for child in list(node):
        sanitized_child = _sanitize_element(child)
        if sanitized_child is not None:
            new_el.append(sanitized_child)
        if child.tail:
            if len(new_el) > 0:
                new_el[-1].tail = (new_el[-1].tail or "") + child.tail
            else:
                new_el.text = (new_el.text or "") + child.tail
    return new_el


def sanitize_svg(raw_svg: str) -> str | None:
    """Parse and strictly sanitize an SVG string, returning safe standalone SVG or None."""
    if not raw_svg or not isinstance(raw_svg, str):
        return None
    trimmed = raw_svg.strip()
    if len(trimmed.encode("utf-8")) > MAX_SVG_BYTES:
        return None
    lowered = trimmed.lower()
    if "<!doctype" in lowered or "<!entity" in lowered or "<script" in lowered:
        return None
    try:
        parsed = ET.fromstring(trimmed)
    except ET.ParseError:
        return None
    if _local_tag_name(parsed.tag) != "svg":
        return None
    sanitized = _sanitize_element(parsed)
    if sanitized is None:
        return None
    sanitized.set("xmlns", _SVG_NS)
    if "viewBox" not in sanitized.attrib:
        w = sanitized.attrib.get("width", "800").replace("px", "").strip() or "800"
        h = sanitized.attrib.get("height", "500").replace("px", "").strip() or "500"
        sanitized.set("viewBox", f"0 0 {w} {h}")
    serialized = ET.tostring(sanitized, encoding="unicode")
    if len(serialized.encode("utf-8")) > MAX_SVG_BYTES:
        return None
    return serialized


def extract_svg_and_caption(raw_text: str) -> tuple[str | None, str]:
    """Extract and sanitize the first SVG block and return a clean caption."""
    if not raw_text:
        return None, ""
    svg_candidate = ""
    caption_source = raw_text
    fenced_match = _FENCED_BLOCK_RE.search(raw_text)
    if fenced_match:
        svg_candidate = fenced_match.group(1)
        caption_source = (raw_text[: fenced_match.start()] + " " + raw_text[fenced_match.end() :]).strip()
    else:
        raw_match = _SVG_BLOCK_RE.search(raw_text)
        if raw_match:
            svg_candidate = raw_match.group(0)
            caption_source = (raw_text[: raw_match.start()] + " " + raw_text[raw_match.end() :]).strip()
    safe_svg = sanitize_svg(svg_candidate) if svg_candidate else None
    caption = re.sub(r"\s+", " ", caption_source).strip()
    if len(caption) > 320:
        caption = caption[:317].rstrip() + "..."
    return safe_svg, caption


def build_diagram_prompt(user_request: str) -> str:
    """Build a focused prompt instructing the AI model to emit a clean standalone SVG diagram."""
    return (
        "Create a crisp, modern vector SVG diagram for the user's request.\n"
        "STRICT OUTPUT RULES:\n"
        "1. Return ONE valid standalone <svg viewBox=\"0 0 800 460\" xmlns=\"http://www.w3.org/2000/svg\">...</svg> block.\n"
        "2. Do NOT include <script>, event attributes, <foreignObject>, external URLs, or images.\n"
        "3. Use clean dark-slate background (#0f172a), rounded cards (#1e293b) with subtle borders (#334155), "
        "bright accent strokes (#38bdf8, #a78bfa, #34d399), white readable text (font-family=\"sans-serif\"), "
        "and clear arrow connectors with <marker> arrowheads.\n"
        "4. Include a clear title near the top and prevent overlapping labels or clipped shapes.\n"
        "5. After the SVG, add a concise 1-sentence explanation.\n\n"
        f"User request: {user_request.strip()}"
    )


def derive_diagram_title(user_request: str) -> str:
    """Build a short readable title for a generated diagram card."""
    cleaned = re.sub(
        r"^(?:please\s+)?(?:draw|create|generate|make|build|design|sketch|render|show)\s+"
        r"(?:me\s+)?(?:a|an|the)?\s*",
        "",
        user_request.strip(),
        flags=re.IGNORECASE,
    )
    cleaned = re.sub(r"[.!?]+$", "", cleaned).strip()
    if not cleaned:
        return "Quadris Diagram"
    title = cleaned[:64].strip()
    return title[0].upper() + title[1:]


def _extract_fallback_steps(user_request: str) -> list[str]:
    stripped = re.sub(
        r"^.*?\b(?:diagram|flowchart|flow\s+chart|architecture|mind\s*map|chart)\s*(?:of|for|showing|about|:)?\s*",
        "",
        user_request.strip(),
        flags=re.IGNORECASE,
    ).strip(" .!?")
    parts = [p.strip() for p in re.split(r"->|=>|,|\bthen\b|\band\b", stripped) if p.strip()]
    if len(parts) >= 2:
        return [p[:22] for p in parts[:4]]
    topic = (stripped or "User Request")[:22]
    return ["Input", topic, "Process", "Output"]


def build_fallback_diagram_svg(user_request: str) -> str:
    """Generate a clean fallback vector flowchart SVG when offline or model SVG fails validation."""
    title = html.escape(derive_diagram_title(user_request))
    steps = _extract_fallback_steps(user_request)
    count = len(steps)
    box_w = 152
    box_h = 84
    gap = 34 if count <= 4 else 20
    total_w = count * box_w + (count - 1) * gap
    start_x = max(24, (800 - total_w) // 2)
    y = 195
    accents = ("#38bdf8", "#818cf8", "#34d399", "#fbbf24")
    nodes_svg: list[str] = []
    for idx, label in enumerate(steps):
        x = start_x + idx * (box_w + gap)
        color = accents[idx % len(accents)]
        safe_label = html.escape(label)
        nodes_svg.append(
            f'<rect x="{x}" y="{y}" width="{box_w}" height="{box_h}" rx="12" '
            f'fill="#1e293b" stroke="{color}" stroke-width="2" />'
        )
        nodes_svg.append(
            f'<text x="{x + box_w // 2}" y="{y + 32}" text-anchor="middle" '
            f'fill="{color}" font-family="sans-serif" font-size="11" font-weight="700">STEP {idx + 1}</text>'
        )
        nodes_svg.append(
            f'<text x="{x + box_w // 2}" y="{y + 56}" text-anchor="middle" '
            f'fill="#f8fafc" font-family="sans-serif" font-size="14" font-weight="600">{safe_label}</text>'
        )
        if idx < count - 1:
            ax1 = x + box_w + 2
            ax2 = x + box_w + gap - 4
            ay = y + box_h // 2
            nodes_svg.append(
                f'<line x1="{ax1}" y1="{ay}" x2="{ax2}" y2="{ay}" '
                f'stroke="#94a3b8" stroke-width="2.5" marker-end="url(#qArrow)" />'
            )

    raw = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 800 380">'
        "<defs>"
        '<marker id="qArrow" markerWidth="10" markerHeight="10" refX="8" refY="3" orient="auto">'
        '<path d="M0,0 L0,6 L9,3 z" fill="#94a3b8" />'
        "</marker>"
        "</defs>"
        '<rect x="0" y="0" width="800" height="380" rx="16" fill="#0f172a" />'
        f'<text x="400" y="72" text-anchor="middle" fill="#f8fafc" font-family="sans-serif" font-size="22" font-weight="700">{title}</text>'
        '<text x="400" y="100" text-anchor="middle" fill="#94a3b8" font-family="sans-serif" font-size="13">Generated by Quadris Vector Diagram Engine</text>'
        + "".join(nodes_svg)
        + "</svg>"
    )
    return sanitize_svg(raw) or raw
