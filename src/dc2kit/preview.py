"""Token-free HTML and terminal previews of Components V2 layouts."""

from __future__ import annotations

import html
import re
from typing import Any

from .constants import (
    ACTION_ROW,
    BUTTON,
    CONTAINER,
    FILE,
    MEDIA_GALLERY,
    SECTION,
    SELECT_TYPES,
    SEPARATOR,
    TEXT_DISPLAY,
    TEXT_INPUT,
    THUMBNAIL,
)

_SAFE_SCHEMES = ("http://", "https://", "mailto:")


def _is_safe_url(url: str) -> bool:
    return url.strip().lower().startswith(_SAFE_SCHEMES)


def _inline(text: str) -> str:
    """Escape HTML, then apply the supported markdown subset.

    Escaping happens first so user content can never inject markup; the
    substitutions afterwards only insert tags around already-escaped text.
    Code spans are handled first via placeholders so markers inside them are
    not reinterpreted.
    """
    escaped = html.escape(text, quote=True)

    code_spans: list[str] = []

    def _stash(m: re.Match) -> str:
        code_spans.append(m.group(1))
        return f"\x00{len(code_spans) - 1}\x00"

    escaped = re.sub(r"`([^`]+)`", _stash, escaped)

    def _link(m: re.Match) -> str:
        label, url = m.group(1), m.group(2).strip()
        if _is_safe_url(html.unescape(url)):
            return f'<a href="{url}">{label}</a>'
        return label

    escaped = re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", _link, escaped)
    escaped = re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", escaped)
    escaped = re.sub(r"(?<!\*)\*([^*]+)\*(?!\*)", r"<em>\1</em>", escaped)
    escaped = re.sub(r"(?<!_)_([^_]+)_(?!_)", r"<em>\1</em>", escaped)

    def _restore(m: re.Match) -> str:
        return f"<code>{code_spans[int(m.group(1))]}</code>"

    escaped = re.sub("\x00(\\d+)\x00", _restore, escaped)
    return escaped


def _md_block(content: str) -> str:
    parts: list[str] = []
    for raw_line in content.splitlines():
        line = raw_line.rstrip()
        if line.startswith("### "):
            parts.append(f"<h3>{_inline(line[4:])}</h3>")
        elif line.startswith("## "):
            parts.append(f"<h2>{_inline(line[3:])}</h2>")
        elif line.startswith("# "):
            parts.append(f"<h1>{_inline(line[2:])}</h1>")
        elif line.startswith("-# "):
            parts.append(f'<p class="subtext">{_inline(line[3:])}</p>')
        elif line.strip() == "":
            continue
        else:
            parts.append(f"<p>{_inline(line)}</p>")
    return "".join(parts)


def _media_url(obj: Any) -> str:
    if isinstance(obj, str):
        return obj
    if isinstance(obj, dict):
        media = obj.get("media")
        if isinstance(media, dict) and isinstance(media.get("url"), str):
            return media["url"]
        file_obj = obj.get("file")
        if isinstance(file_obj, dict) and isinstance(file_obj.get("url"), str):
            return file_obj["url"]
        if isinstance(media, str):
            return media
        if isinstance(obj.get("url"), str):
            return obj["url"]
    return ""


def _accent_hex(comp: dict) -> str | None:
    color = comp.get("accent_color")
    if isinstance(color, int) and not isinstance(color, bool):
        return f"#{color & 0xFFFFFF:06x}"
    if isinstance(color, str) and color.strip():
        c = color.strip()
        return c if c.startswith("#") else f"#{c}"
    return None


def _render_html(comp: Any) -> str:
    if not isinstance(comp, dict):
        return f'<pre class="unknown">{html.escape(repr(comp))}</pre>'
    ctype = comp.get("type")

    if ctype == CONTAINER:
        accent = _accent_hex(comp)
        style = f' style="--accent:{html.escape(accent, quote=True)}"' if accent else ""
        inner = "".join(_render_html(c) for c in comp.get("components") or [])
        return f'<div class="container"{style}>{inner}</div>'

    if ctype == TEXT_DISPLAY:
        return f'<div class="text-display">{_md_block(str(comp.get("content", "")))}</div>'

    if ctype == SEPARATOR:
        spacing = comp.get("spacing")
        cls = "separator"
        if spacing == 2:
            cls += " separator-lg"
        elif spacing == 1:
            cls += " separator-sm"
        divider = comp.get("divider", True)
        if divider is False:
            cls += " separator-transparent"
        return f'<hr class="{cls}">'

    if ctype == SECTION:
        inner = "".join(_render_html(c) for c in comp.get("components") or [])
        accessory = comp.get("accessory")
        acc = _render_html(accessory) if isinstance(accessory, dict) else ""
        return (
            f'<div class="section"><div class="section-texts">{inner}</div>'
            f'<div class="section-accessory">{acc}</div></div>'
        )

    if ctype == THUMBNAIL:
        url = _media_url(comp)
        if url and _is_safe_url(url):
            return f'<img class="thumbnail" src="{html.escape(url, quote=True)}" alt="">'
        return f'<div class="thumbnail thumbnail-missing">{html.escape(url)}</div>'

    if ctype == MEDIA_GALLERY:
        imgs = []
        for item in comp.get("items") or []:
            url = _media_url(item)
            if url and _is_safe_url(url):
                imgs.append(f'<img src="{html.escape(url, quote=True)}" alt="">')
        return f'<div class="media-gallery">{"".join(imgs)}</div>'

    if ctype == FILE:
        file_obj = comp.get("file") if isinstance(comp.get("file"), dict) else {}
        filename = (
            file_obj.get("filename")
            or comp.get("name")
            or comp.get("filename")
            or _media_url(comp).rsplit("/", 1)[-1]
            or "file"
        )
        return (
            f'<div class="file-chip"><span class="file-icon" aria-hidden="true">FILE</span>'
            f"<span>{_inline(str(filename))}</span></div>"
        )

    if ctype == ACTION_ROW:
        inner = "".join(_render_html(c) for c in comp.get("components") or [])
        return f'<div class="action-row">{inner}</div>'

    if ctype == BUTTON:
        label = comp.get("label", "")
        style = comp.get("style")
        text = _inline(str(label)) if label else ""
        emoji = comp.get("emoji")
        if isinstance(emoji, dict) and isinstance(emoji.get("name"), str):
            text = f"{html.escape(emoji['name'])} {text}".strip()
        if style == 5:
            url = comp.get("url", "")
            if url and _is_safe_url(str(url)):
                return f'<a class="button button-link" href="{html.escape(str(url), quote=True)}">{text}</a>'
            return f'<span class="button button-link">{text}</span>'
        style_cls = {1: "button-primary", 2: "button-secondary", 3: "button-success", 4: "button-danger"}.get(style, "button-secondary")
        return f'<button type="button" class="button {style_cls}">{text}</button>'

    if ctype in SELECT_TYPES:
        placeholder = comp.get("placeholder") or "Select an option"
        options = comp.get("options") or []
        opts = []
        opts.append(f'<option value="">{html.escape(str(placeholder))}</option>')
        for opt in options:
            if isinstance(opt, dict):
                label = opt.get("label", "")
                value = opt.get("value", label)
                opts.append(
                    f'<option value="{html.escape(str(value), quote=True)}">{html.escape(str(label))}</option>'
                )
        return f'<select class="select">{"".join(opts)}</select>'

    if ctype == TEXT_INPUT:
        label = comp.get("label", "")
        placeholder = comp.get("placeholder", "")
        return (
            f'<label class="text-input"><span>{html.escape(str(label))}</span>'
            f'<input type="text" placeholder="{html.escape(str(placeholder), quote=True)}"></label>'
        )

    inner = "".join(_render_html(c) for c in comp.get("components") or []) if isinstance(comp.get("components"), list) else ""
    return f'<div class="unknown">{inner}<pre>{html.escape(repr(comp))}</pre></div>'


_CSS = """
:root{color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;padding:24px;background:#313338;color:#dbdee1;font-family:"Segoe UI",system-ui,-apple-system,sans-serif}
.preview{max-width:720px;margin:0 auto}
h1.page-title{font-size:20px;font-weight:600;color:#f2f3f5;margin:0 0 16px}
.container{position:relative;background:#2b2d31;border:1px solid #1e1f22;border-radius:8px;padding:16px;margin:0 0 16px;overflow:hidden}
.container::before{content:"";position:absolute;left:0;top:0;bottom:0;width:4px;background:var(--accent,#2b2d31)}
.container{padding-left:20px}
.text-display p{margin:2px 0;line-height:1.4;font-size:15px;overflow-wrap:anywhere}
.text-display h1{font-size:22px;margin:2px 0 6px;color:#f2f3f5}
.text-display h2{font-size:18px;margin:2px 0 6px;color:#f2f3f5}
.text-display h3{font-size:16px;margin:2px 0 4px;color:#f2f3f5}
.text-display .subtext{font-size:12px;color:#b5bac1}
.text-display a{color:#00a8fc;text-decoration:none}
.text-display a:hover{text-decoration:underline}
.text-display code{background:#1e1f22;border-radius:4px;padding:1px 4px;font-family:ui-monospace,monospace;font-size:13px}
hr.separator{border:none;border-top:1px solid #3f4147;margin:12px 0}
hr.separator-sm{margin:8px 0}
hr.separator-lg{margin:16px 0}
hr.separator-transparent{border-top-color:transparent}
.section{display:flex;gap:16px;align-items:flex-start}
.section-texts{flex:1;min-width:0}
.thumbnail{width:80px;height:80px;object-fit:cover;border-radius:8px;flex:none}
.media-gallery{display:flex;flex-wrap:wrap;gap:8px;margin:8px 0}
.media-gallery img{max-width:100%;border-radius:8px}
.file-chip{display:inline-flex;gap:8px;align-items:center;background:#1e1f22;border:1px solid #3f4147;border-radius:8px;padding:8px 12px;margin:4px 0;font-size:14px}
.file-icon{font-size:10px;font-weight:700;color:#b5bac1;border:1px solid #4e5058;border-radius:4px;padding:2px 4px}
.action-row{display:flex;flex-wrap:wrap;gap:8px;margin-top:12px}
.button,a.button{border:none;border-radius:6px;padding:8px 16px;font-size:14px;font-weight:500;cursor:pointer;text-decoration:none;display:inline-block}
.button-primary{background:#5865f2;color:#fff}
.button-secondary{background:#4e5058;color:#fff}
.button-success{background:#248046;color:#fff}
.button-danger{background:#da373c;color:#fff}
.button-link{background:#4e5058;color:#fff}
.select{background:#1e1f22;color:#dbdee1;border:1px solid #1e1f22;border-radius:6px;padding:8px;min-width:200px;flex:1}
.text-input{display:flex;flex-direction:column;gap:4px;font-size:13px;color:#b5bac1}
.text-input input{background:#1e1f22;border:1px solid #1e1f22;border-radius:6px;color:#dbdee1;padding:8px}
pre.unknown{background:#1e1f22;padding:8px;border-radius:6px;overflow:auto}
"""


def render_html(components: Any, title: str = "Discord Components V2 Preview") -> str:
    """Render a layout to a self-contained, XSS-escaped HTML document."""
    if isinstance(components, dict):
        if isinstance(components.get("components"), list) and "type" not in components:
            items = components["components"]
        else:
            items = [components]
    elif isinstance(components, list):
        items = components
    else:
        items = []
    body = "".join(_render_html(c) for c in items)
    safe_title = html.escape(str(title))
    return (
        "<!DOCTYPE html>\n"
        '<html lang="en">\n<head>\n<meta charset="utf-8">\n'
        '<meta name="viewport" content="width=device-width, initial-scale=1">\n'
        f"<title>{safe_title}</title>\n<style>{_CSS}</style>\n</head>\n<body>\n"
        f'<main class="preview"><h1 class="page-title">{safe_title}</h1>\n{body}\n</main>\n</body>\n</html>\n'
    )


# ---------------------------------------------------------------------------
# Terminal preview
# ---------------------------------------------------------------------------

def _render_text(comp: Any, depth: int = 0) -> list[str]:
    indent = "  " * depth
    if not isinstance(comp, dict):
        return [f"{indent}{comp!r}"]
    ctype = comp.get("type")

    if ctype == CONTAINER:
        lines = []
        accent = comp.get("accent_color")
        label = f"Container (accent: {accent})" if accent is not None else "Container"
        lines.append(f"{indent}+- {label} " + "-" * max(0, 40 - len(label)))
        for child in comp.get("components") or []:
            lines.extend(_render_text(child, depth + 1))
        lines.append(f"{indent}+- end Container")
        return lines

    if ctype == TEXT_DISPLAY:
        content = str(comp.get("content", ""))
        return [f"{indent}{line}" if line else indent for line in content.splitlines()] or [indent]

    if ctype == SEPARATOR:
        return [f"{indent}" + "-" * 48]

    if ctype == SECTION:
        lines: list[str] = []
        for child in comp.get("components") or []:
            lines.extend(_render_text(child, depth))
        accessory = comp.get("accessory")
        if isinstance(accessory, dict):
            lines.extend(_render_text(accessory, depth))
        return lines

    if ctype == THUMBNAIL:
        return [f"{indent}[thumbnail: {_media_url(comp)}]"]

    if ctype == MEDIA_GALLERY:
        return [
            f"{indent}[image: {_media_url(item)}]"
            for item in comp.get("items") or []
        ]

    if ctype == FILE:
        file_obj = comp.get("file") if isinstance(comp.get("file"), dict) else {}
        filename = (
            file_obj.get("filename")
            or comp.get("name")
            or _media_url(comp).rsplit("/", 1)[-1]
            or "file"
        )
        return [f"{indent}[file: {filename}]"]

    if ctype == ACTION_ROW:
        parts: list[str] = []
        for child in comp.get("components") or []:
            ct = child.get("type") if isinstance(child, dict) else None
            if ct == BUTTON:
                label = str(child.get("label", "") or child.get("custom_id", "button"))
                if child.get("style") == 5:
                    parts.append(f"[<{label}>]({child.get('url', '')})")
                else:
                    parts.append(f"[{label}]")
            elif ct in SELECT_TYPES:
                placeholder = child.get("placeholder") or "select"
                opts = child.get("options") or []
                labels = ", ".join(str(o.get("label", "")) for o in opts if isinstance(o, dict))
                parts.append(f"[{placeholder}: {labels}]" if labels else f"[{placeholder} v]")
            elif ct == TEXT_INPUT:
                parts.append(f"<input: {child.get('label', '')}>")
            else:
                parts.extend(_render_text(child, depth))
        return [f"{indent}" + "  ".join(parts)] if parts else [indent]

    if ctype == BUTTON:
        label = str(comp.get("label", "") or comp.get("custom_id", "button"))
        if comp.get("style") == 5:
            return [f"{indent}[<{label}>]({comp.get('url', '')})"]
        return [f"{indent}[{label}]"]

    if ctype in SELECT_TYPES:
        return [f"{indent}[{comp.get('placeholder') or 'select'} v]"]

    if ctype == TEXT_INPUT:
        return [f"{indent}<input: {comp.get('label', '')}>"]

    lines = [f"{indent}<type {ctype}>"]
    for child in comp.get("components") or []:
        lines.extend(_render_text(child, depth + 1))
    return lines


def render_text(components: Any) -> str:
    """Render a layout as a plain-text terminal preview."""
    if isinstance(components, dict):
        if isinstance(components.get("components"), list) and "type" not in components:
            items = components["components"]
        else:
            items = [components]
    elif isinstance(components, list):
        items = components
    else:
        items = []
    lines: list[str] = []
    for comp in items:
        lines.extend(_render_text(comp))
    return "\n".join(lines) + ("\n" if lines else "")


__all__ = ["render_html", "render_text"]
