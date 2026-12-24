"""Migrate a classic Discord embed dict to a Components V2 layout."""

from __future__ import annotations

from typing import Any

from .constants import (
    CONTAINER,
    MEDIA_GALLERY,
    SECTION,
    SEPARATOR,
    TEXT_DISPLAY,
    THUMBNAIL,
)


def _url_of(value: Any) -> str:
    if isinstance(value, str):
        return value
    if isinstance(value, dict):
        url = value.get("url")
        if isinstance(url, str):
            return url
    return ""


def _footer_text(footer: Any) -> str:
    if isinstance(footer, str):
        return footer
    if isinstance(footer, dict):
        text = footer.get("text")
        if isinstance(text, str):
            return text
    return ""


def _accent_color(color: Any) -> int | None:
    if isinstance(color, bool):
        return None
    if isinstance(color, int):
        return color
    if isinstance(color, str):
        s = color.strip().lstrip("#")
        try:
            return int(s, 16)
        except ValueError:
            return None
    return None


def _text(content: str) -> dict:
    return {"type": TEXT_DISPLAY, "content": content}


def embed_to_v2(embed: dict) -> list[dict]:
    """Convert a Discord embed dict into a Components V2 layout.

    The result is a single-element list containing a Container with:

    * a ``Section`` + ``Thumbnail`` accessory when the embed has a thumbnail
      (otherwise plain TextDisplay header lines),
    * a ``Separator`` before any body/image/footer content,
    * one TextDisplay per field,
    * a ``MediaGallery`` for the embed image, and
    * footer text as ``-# ...`` subtext.

    ``title``/``description``/``color``/``fields``/``image``/``thumbnail``/
    ``footer``/``url`` are read from ``embed``; missing keys are skipped.
    """
    if not isinstance(embed, dict):
        raise TypeError("embed must be a dict")
    # Accept {"embeds": [embed, ...]} payloads as a convenience.
    if isinstance(embed.get("embeds"), list) and embed["embeds"] and isinstance(embed["embeds"][0], dict):
        embed = embed["embeds"][0]

    title = embed.get("title") if isinstance(embed.get("title"), str) else ""
    description = embed.get("description") if isinstance(embed.get("description"), str) else ""
    url = embed.get("url") if isinstance(embed.get("url"), str) else ""
    thumbnail_url = _url_of(embed.get("thumbnail"))
    image_url = _url_of(embed.get("image"))
    footer = _footer_text(embed.get("footer"))
    fields = embed.get("fields") if isinstance(embed.get("fields"), list) else []

    header: list[dict] = []
    if title:
        heading = f"### [{title}]({url})" if url else f"### {title}"
        header.append(_text(heading))
    if description:
        header.append(_text(description))
    if url and not title:
        header.append(_text(url))

    body: list[dict] = []
    for f in fields:
        if not isinstance(f, dict):
            continue
        name = f.get("name") if isinstance(f.get("name"), str) else ""
        value = f.get("value") if isinstance(f.get("value"), str) else ""
        if name and value:
            body.append(_text(f"**{name}**\n{value}"))
        elif name:
            body.append(_text(f"**{name}**"))
        elif value:
            body.append(_text(value))

    components: list[dict] = []

    if thumbnail_url:
        section_texts = header[:3]
        if not section_texts:
            section_texts = [_text(url or "\u200b")]
        components.append(
            {
                "type": SECTION,
                "components": section_texts,
                "accessory": {"type": THUMBNAIL, "media": {"url": thumbnail_url}},
            }
        )
        # Any header lines beyond the Section's 3 slots stay as plain text.
        components.extend(header[3:])
    else:
        components.extend(header)

    tail: list[dict] = []
    tail.extend(body)
    if image_url:
        tail.append(
            {
                "type": MEDIA_GALLERY,
                "items": [{"media": {"url": image_url}}],
            }
        )
    if footer:
        tail.append(_text(f"-# {footer}"))

    if tail:
        if components:
            components.append({"type": SEPARATOR, "divider": True, "spacing": 1})
        components.extend(tail)

    if not components:
        components.append(_text("\u200b"))

    container: dict[str, Any] = {"type": CONTAINER, "components": components}
    accent = _accent_color(embed.get("color"))
    if accent is not None:
        container["accent_color"] = accent
    container["spoiler"] = False

    return [container]


__all__ = ["embed_to_v2"]
