"""Tiny typed builders for Discord Components V2 layouts.

Each helper returns a plain ``dict`` matching Discord's wire format (the
same shape :func:`dc2kit.validate_layout` checks), so layouts can be built
programmatically instead of by hand-writing type IDs. Invalid arguments
raise ``TypeError``/``ValueError`` at build time rather than producing a
layout Discord would reject. No runtime dependencies.
"""

from __future__ import annotations

from typing import Any, Mapping, Sequence

from .constants import (
    ACTION_ROW,
    BUTTON,
    CONTAINER,
    FILE,
    MAX_ACTION_ROW_ITEMS,
    MAX_BUTTON_LABEL_LEN,
    MAX_CUSTOM_ID_LEN,
    MAX_MEDIA_GALLERY_ITEMS,
    MAX_SECTION_COMPONENTS,
    MAX_TEXT_DISPLAY_LEN,
    MEDIA_GALLERY,
    SECTION,
    SELECT_TYPES,
    SEPARATOR,
    TEXT_DISPLAY,
    TEXT_INPUT,
    THUMBNAIL,
)

# Component types allowed as a direct child of a Container / ActionRow.
_CONTAINER_CHILDREN = frozenset(
    {TEXT_DISPLAY, SECTION, SEPARATOR, MEDIA_GALLERY, FILE, ACTION_ROW}
)
_ACTION_ROW_CHILDREN = frozenset({BUTTON, TEXT_INPUT} | set(SELECT_TYPES))


def _check_int(name: str, value: Any) -> int:
    if isinstance(value, bool) or not isinstance(value, int):
        raise TypeError(f"{name} must be an int, got {type(value).__name__}")
    return value


def _check_str(name: str, value: Any, *, max_len: int | None = None) -> str:
    if not isinstance(value, str):
        raise TypeError(f"{name} must be a str, got {type(value).__name__}")
    if value == "":
        raise ValueError(f"{name} must not be empty")
    if max_len is not None and len(value) > max_len:
        raise ValueError(f"{name} is {len(value)} chars; maximum is {max_len}")
    return value


def text_display(content: str) -> dict[str, Any]:
    """Return a TextDisplay component (type 10) with ``content``."""
    _check_str("content", content, max_len=MAX_TEXT_DISPLAY_LEN)
    return {"type": TEXT_DISPLAY, "content": content}


def separator(divider: bool = True, spacing: int = 1) -> dict[str, Any]:
    """Return a Separator component (type 14). ``spacing`` is 1 or 2."""
    if not isinstance(divider, bool):
        raise TypeError(f"divider must be a bool, got {type(divider).__name__}")
    _check_int("spacing", spacing)
    if spacing not in (1, 2):
        raise ValueError(f"spacing must be 1 or 2, got {spacing!r}")
    return {"type": SEPARATOR, "divider": divider, "spacing": spacing}


def button(
    label: str,
    *,
    custom_id: str | None = None,
    url: str | None = None,
    style: int = 1,
    disabled: bool = False,
) -> dict[str, Any]:
    """Return a Button component (type 2).

    Non-link buttons (styles 1-4) require ``custom_id`` and must not carry a
    ``url``. Link buttons (style 5) require ``url`` and must not carry a
    ``custom_id``; passing ``url`` with the default style is treated as a
    link button for convenience.
    """
    _check_str("label", label, max_len=MAX_BUTTON_LABEL_LEN)
    _check_int("style", style)
    if style not in (1, 2, 3, 4, 5):
        raise ValueError(f"style must be 1-5, got {style!r}")
    if not isinstance(disabled, bool):
        raise TypeError(f"disabled must be a bool, got {type(disabled).__name__}")
    if custom_id is not None:
        _check_str("custom_id", custom_id, max_len=MAX_CUSTOM_ID_LEN)
    if url is not None:
        _check_str("url", url)

    if url is not None:
        if custom_id is not None:
            raise ValueError("link buttons (url given) must not have a custom_id")
        if style == 1:
            style = 5
        elif style != 5:
            raise ValueError(f"a button with a url must use style 5, got style {style}")
    elif style == 5:
        raise ValueError("link buttons (style 5) require a url")
    elif custom_id is None:
        raise ValueError("non-link buttons require a custom_id")

    comp: dict[str, Any] = {"type": BUTTON, "style": style, "label": label}
    if url is not None:
        comp["url"] = url
    else:
        comp["custom_id"] = custom_id
    if disabled:
        comp["disabled"] = True
    return comp


def _as_component(value: Any, *, allowed: frozenset[int], what: str) -> dict[str, Any]:
    if isinstance(value, str):
        return text_display(value)
    if not isinstance(value, Mapping):
        raise TypeError(f"{what} must be a component dict or str, got {type(value).__name__}")
    comp = dict(value)
    ctype = comp.get("type")
    if ctype not in allowed:
        raise ValueError(f"{what} has disallowed type {ctype!r}; expected one of {sorted(allowed)}")
    return comp


def action_row(*components: Mapping[str, Any]) -> dict[str, Any]:
    """Return an ActionRow (type 1) holding 1-5 buttons/selects/text inputs."""
    if not components:
        raise ValueError("action_row requires at least one component")
    if len(components) > MAX_ACTION_ROW_ITEMS:
        raise ValueError(
            f"action_row has {len(components)} items; maximum is {MAX_ACTION_ROW_ITEMS}"
        )
    rows: list[dict[str, Any]] = []
    for c in components:
        if isinstance(c, str):
            raise TypeError("action_row component must be a component dict, got str")
        rows.append(_as_component(c, allowed=_ACTION_ROW_CHILDREN, what="action_row component"))
    return {"type": ACTION_ROW, "components": rows}


def section(
    *texts: str | Mapping[str, Any],
    accessory: str | Mapping[str, Any] | None = None,
) -> dict[str, Any]:
    """Return a Section (type 9) of 1-3 TextDisplay components.

    ``texts`` may be plain strings (converted via :func:`text_display`) or
    TextDisplay dicts. ``accessory`` may be a Thumbnail/Button dict, or a URL
    string (used as a Thumbnail).
    """
    if not texts:
        raise ValueError("section requires at least one TextDisplay")
    if len(texts) > MAX_SECTION_COMPONENTS:
        raise ValueError(
            f"section has {len(texts)} components; maximum is {MAX_SECTION_COMPONENTS}"
        )
    comps = [
        text_display(t) if isinstance(t, str)
        else _as_component(t, allowed=frozenset({TEXT_DISPLAY}), what="section component")
        for t in texts
    ]
    comp: dict[str, Any] = {"type": SECTION, "components": comps}
    if accessory is not None:
        if isinstance(accessory, str):
            _check_str("accessory url", accessory)
            comp["accessory"] = {"type": THUMBNAIL, "media": {"url": accessory}}
        elif isinstance(accessory, Mapping):
            acc = dict(accessory)
            if acc.get("type") not in (THUMBNAIL, BUTTON):
                raise ValueError(
                    f"section accessory must be a Thumbnail or Button, got type {acc.get('type')!r}"
                )
            comp["accessory"] = acc
        else:
            raise TypeError(
                f"accessory must be a dict or URL str, got {type(accessory).__name__}"
            )
    return comp


def container(
    *components: str | Mapping[str, Any],
    accent_color: int | None = None,
    spoiler: bool = False,
) -> dict[str, Any]:
    """Return a Container (type 17) holding one or more child components.

    Plain strings are converted to TextDisplay components. ``accent_color``,
    when given, must be an int in ``0..0xFFFFFF``.
    """
    if not components:
        raise ValueError("container requires at least one component")
    if not isinstance(spoiler, bool):
        raise TypeError(f"spoiler must be a bool, got {type(spoiler).__name__}")
    if accent_color is not None:
        _check_int("accent_color", accent_color)
        if not 0 <= accent_color <= 0xFFFFFF:
            raise ValueError(f"accent_color must be 0-16777215, got {accent_color!r}")
    comps = [_as_component(c, allowed=_CONTAINER_CHILDREN, what="container component")
             for c in components]
    comp: dict[str, Any] = {"type": CONTAINER, "components": comps}
    if accent_color is not None:
        comp["accent_color"] = accent_color
    if spoiler:
        comp["spoiler"] = True
    return comp


def media_gallery(*urls: str | Mapping[str, Any]) -> dict[str, Any]:
    """Return a MediaGallery (type 12) with 1-10 items.

    Each argument is normally an image URL string; a media-item dict
    (``{"media": {"url": ...}}``) or ``{"url": ...}`` dict is also accepted.
    """
    if not urls:
        raise ValueError("media_gallery requires at least one item")
    if len(urls) > MAX_MEDIA_GALLERY_ITEMS:
        raise ValueError(
            f"media_gallery has {len(urls)} items; maximum is {MAX_MEDIA_GALLERY_ITEMS}"
        )
    items: list[dict[str, Any]] = []
    for u in urls:
        if isinstance(u, str):
            _check_str("media url", u)
            items.append({"media": {"url": u}})
        elif isinstance(u, Mapping):
            media = u.get("media")
            if isinstance(media, Mapping) and isinstance(media.get("url"), str) and media["url"]:
                items.append({"media": {"url": media["url"]}})
            elif isinstance(u.get("url"), str) and u["url"]:
                items.append({"media": {"url": u["url"]}})
            else:
                raise ValueError("media_gallery item dict requires media.url")
        else:
            raise TypeError(f"media url must be a str or dict, got {type(u).__name__}")
    return {"type": MEDIA_GALLERY, "items": items}


def _page_item(item: Any) -> dict[str, Any]:
    if isinstance(item, Mapping):
        return _as_component(item, allowed=_CONTAINER_CHILDREN, what="paginate item")
    if item is None:
        raise TypeError("paginate items must not be None")
    return text_display(str(item))


def paginate(
    items: Sequence[Any],
    page: int = 0,
    page_size: int = 5,
    *,
    title: str | None = None,
    id_prefix: str = "dc2kit_page",
) -> dict[str, Any]:
    """Return a paginated layout as a single Container component dict.

    ``items`` are strings (rendered as TextDisplay) or Container-child
    component dicts. ``page`` is clamped into range, so out-of-range values
    show the first/last page instead of raising. The container ends with an
    ActionRow of Previous / ``Page X of Y`` / Next buttons (disabled at the
    bounds); pass the result as ``[paginate(...)]`` to
    :func:`dc2kit.validate_layout`, or hand it to your Discord library.
    """
    if isinstance(items, (str, bytes)) or not isinstance(items, Sequence):
        raise TypeError("items must be a sequence (e.g. a list), not a single value/str")
    _check_int("page", page)
    _check_int("page_size", page_size)
    if page_size < 1:
        raise ValueError(f"page_size must be at least 1, got {page_size}")
    _check_str("id_prefix", id_prefix)
    if title is not None:
        _check_str("title", title)

    total = len(items)
    total_pages = max(1, -(-total // page_size))  # ceil, at least 1
    page = min(max(page, 0), total_pages - 1)

    prev_id = f"{id_prefix}:prev:{max(page - 1, 0)}"
    page_id = f"{id_prefix}:page:{page}"
    next_id = f"{id_prefix}:next:{min(page + 1, total_pages - 1)}"
    for cid in (prev_id, page_id, next_id):
        if len(cid) > MAX_CUSTOM_ID_LEN:
            raise ValueError(f"id_prefix produces a custom_id over {MAX_CUSTOM_ID_LEN} chars")

    children: list[dict[str, Any]] = []
    if title is not None:
        children.append(text_display(f"### {title}"))
    page_items = items[page * page_size : (page + 1) * page_size] if total else []
    if page_items:
        if children:
            children.append(separator())
        children.extend(_page_item(item) for item in page_items)
    elif not children:
        children.append(text_display("No items to display."))
    children.append(separator())
    children.append(
        action_row(
            button("Previous", custom_id=prev_id, style=2, disabled=page == 0),
            button(
                f"Page {page + 1} of {total_pages}",
                custom_id=page_id,
                style=1,
                disabled=True,
            ),
            button(
                "Next",
                custom_id=next_id,
                style=2,
                disabled=page >= total_pages - 1,
            ),
        )
    )
    return container(*children)


__all__ = [
    "text_display",
    "separator",
    "button",
    "action_row",
    "section",
    "container",
    "media_gallery",
    "paginate",
]
