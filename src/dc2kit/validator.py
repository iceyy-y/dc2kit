"""Offline validator for Discord Components V2 layouts."""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from .constants import (
    ACTION_ROW,
    BUTTON,
    COMPONENT_TYPES,
    CONTAINER,
    FILE,
    MAX_ACTION_ROW_ITEMS,
    MAX_BUTTON_LABEL_LEN,
    MAX_CUSTOM_ID_LEN,
    MAX_MEDIA_GALLERY_ITEMS,
    MAX_SECTION_COMPONENTS,
    MAX_SELECT_OPTIONS,
    MAX_TEXT_DISPLAY_LEN,
    MAX_TOTAL_COMPONENTS,
    MAX_TOTAL_TEXT_CHARS,
    MEDIA_GALLERY,
    SECTION,
    SELECT_TYPES,
    SEPARATOR,
    TEXT_DISPLAY,
    TEXT_INPUT,
    THUMBNAIL,
)

# Types allowed as a direct child of an ActionRow.
_ACTION_ROW_CHILDREN = frozenset({BUTTON, TEXT_INPUT} | set(SELECT_TYPES))
# Types allowed as a direct child of a Container.
_CONTAINER_CHILDREN = frozenset(
    {TEXT_DISPLAY, SECTION, SEPARATOR, MEDIA_GALLERY, FILE, ACTION_ROW}
)
# Types that must live inside an ActionRow (or, for Button, as a Section accessory).
_TOP_LEVEL_DISALLOWED = frozenset({BUTTON, TEXT_INPUT, THUMBNAIL} | set(SELECT_TYPES))


@dataclass
class ValidationIssue:
    severity: str
    code: str
    path: str
    message: str

    def __str__(self) -> str:  # pragma: no cover - trivial
        return f"{self.path}: [{self.code}] {self.message}"


@dataclass
class ValidationReport:
    valid: bool = False
    total_components: int = 0
    total_text_chars: int = 0
    issues: list[ValidationIssue] = field(default_factory=list)

    def __post_init__(self) -> None:
        # `valid` always reflects the absence of error-severity issues.
        self.valid = not any(i.severity == "error" for i in self.issues)


def _media_url(obj: Any) -> str:
    """Best-effort extraction of a media URL from common Discord shapes."""
    if isinstance(obj, str):
        return obj
    if isinstance(obj, dict):
        media = obj.get("media")
        if isinstance(media, dict) and isinstance(media.get("url"), str):
            return media["url"]
        file_obj = obj.get("file")
        if isinstance(file_obj, dict) and isinstance(file_obj.get("url"), str):
            return file_obj["url"]
        if isinstance(obj.get("url"), str):
            return obj["url"]
        if isinstance(media, str):
            return media
        if isinstance(file_obj, str):
            return file_obj
    return ""


class _Validator:
    def __init__(self) -> None:
        self.issues: list[ValidationIssue] = []
        self.total_components = 0
        self.total_text_chars = 0

    def error(self, code: str, path: str, message: str) -> None:
        self.issues.append(
            ValidationIssue(severity="error", code=code, path=path, message=message)
        )

    # -- text accounting -------------------------------------------------
    def _count_text(self, comp: dict) -> None:
        ctype = comp.get("type")
        total = 0

        def add(value: Any) -> None:
            nonlocal total
            if isinstance(value, str):
                total += len(value)

        if ctype == TEXT_DISPLAY:
            add(comp.get("content"))
        if ctype == BUTTON:
            add(comp.get("label"))
            add(comp.get("emoji", {}).get("name") if isinstance(comp.get("emoji"), dict) else None)
        if ctype == TEXT_INPUT:
            add(comp.get("label"))
            add(comp.get("placeholder"))
        if ctype in SELECT_TYPES:
            add(comp.get("placeholder"))
            options = comp.get("options")
            if isinstance(options, list):
                for opt in options:
                    if isinstance(opt, dict):
                        add(opt.get("label"))
                        add(opt.get("description"))
        # Generic fallbacks for shapes the migrator / callers may produce.
        if ctype == FILE:
            add(comp.get("name"))
        self.total_text_chars += total

    # -- per-component checks --------------------------------------------
    def _check_common(self, comp: dict, path: str) -> None:
        ctype = comp.get("type")
        custom_id = comp.get("custom_id")
        if isinstance(custom_id, str) and len(custom_id) > MAX_CUSTOM_ID_LEN:
            self.error(
                "CUSTOM_ID_TOO_LONG",
                f"{path}.custom_id",
                f"custom_id is {len(custom_id)} chars; maximum is {MAX_CUSTOM_ID_LEN}",
            )
        if ctype == BUTTON:
            self._check_button(comp, path)
        elif ctype in SELECT_TYPES:
            self._check_select(comp, path)
        elif ctype == TEXT_DISPLAY:
            self._check_text_display(comp, path)
        elif ctype == TEXT_INPUT:
            if not isinstance(comp.get("label"), str) or not comp.get("label", "").strip():
                self.error("MISSING_LABEL", f"{path}.label", "TextInput requires a label")
            if not isinstance(custom_id, str) or not custom_id:
                self.error("MISSING_CUSTOM_ID", f"{path}.custom_id", "TextInput requires a custom_id")
        elif ctype == THUMBNAIL:
            if not _media_url(comp):
                self.error("MISSING_MEDIA_URL", f"{path}.media.url", "Thumbnail requires media.url")
        elif ctype == FILE:
            file_obj = comp.get("file")
            url = _media_url(comp)
            if not url:
                self.error("MISSING_MEDIA_URL", f"{path}.file.url", "File requires file.url")
            _ = file_obj

    def _check_button(self, comp: dict, path: str) -> None:
        style = comp.get("style")
        label = comp.get("label")
        if isinstance(label, str) and len(label) > MAX_BUTTON_LABEL_LEN:
            self.error(
                "BUTTON_LABEL_TOO_LONG",
                f"{path}.label",
                f"button label is {len(label)} chars; maximum is {MAX_BUTTON_LABEL_LEN}",
            )
        if style is not None and style not in (1, 2, 3, 4, 5):
            self.error("INVALID_BUTTON_STYLE", f"{path}.style", f"invalid button style {style!r}; expected 1-5")
        if style == 5:  # Link button
            url = comp.get("url")
            if not isinstance(url, str) or not url:
                self.error("MISSING_URL", f"{path}.url", "link button (style 5) requires a url")
            if isinstance(comp.get("custom_id"), str) and comp.get("custom_id"):
                self.error(
                    "LINK_BUTTON_CUSTOM_ID",
                    f"{path}.custom_id",
                    "link button (style 5) must not have a custom_id",
                )
        else:
            custom_id = comp.get("custom_id")
            if not isinstance(custom_id, str) or not custom_id:
                self.error(
                    "MISSING_CUSTOM_ID",
                    f"{path}.custom_id",
                    "non-link button requires a custom_id",
                )

    def _check_select(self, comp: dict, path: str) -> None:
        options = comp.get("options")
        if isinstance(options, list) and len(options) > MAX_SELECT_OPTIONS:
            self.error(
                "TOO_MANY_OPTIONS",
                f"{path}.options",
                f"select has {len(options)} options; maximum is {MAX_SELECT_OPTIONS}",
            )
        custom_id = comp.get("custom_id")
        if not isinstance(custom_id, str) or not custom_id:
            self.error(
                "MISSING_CUSTOM_ID",
                f"{path}.custom_id",
                "select requires a custom_id",
            )

    def _check_text_display(self, comp: dict, path: str) -> None:
        content = comp.get("content")
        if not isinstance(content, str) or content == "":
            self.error("MISSING_CONTENT", f"{path}.content", "TextDisplay requires non-empty content")
        elif len(content) > MAX_TEXT_DISPLAY_LEN:
            self.error(
                "TEXT_DISPLAY_TOO_LONG",
                f"{path}.content",
                f"TextDisplay content is {len(content)} chars; maximum is {MAX_TEXT_DISPLAY_LEN}",
            )

    # -- structural checks -------------------------------------------------
    def walk_list(self, items: Any, path: str, context: str) -> None:
        if not isinstance(items, list):
            self.error("INVALID_COMPONENTS", path, "components must be a list")
            return
        for i, item in enumerate(items):
            self.walk(item, f"{path}[{i}]", context)

    def walk(self, comp: Any, path: str, context: str) -> None:
        if not isinstance(comp, dict):
            self.error("INVALID_COMPONENT", path, "component must be an object")
            return
        self.total_components += 1
        ctype = comp.get("type")

        if ctype is None:
            self.error("MISSING_TYPE", f"{path}.type", "component is missing a type")
            self._count_text(comp)
            return
        if ctype not in COMPONENT_TYPES:
            self.error("INVALID_COMPONENT_TYPE", f"{path}.type", f"unknown component type {ctype!r}")
            self._count_text(comp)
            return

        self._count_text(comp)
        self._check_common(comp, path)
        self._check_nesting(ctype, path, context)

        if ctype == ACTION_ROW:
            children = comp.get("components")
            if not isinstance(children, list):
                self.error("INVALID_COMPONENTS", f"{path}.components", "ActionRow requires a components list")
            else:
                if len(children) > MAX_ACTION_ROW_ITEMS:
                    self.error(
                        "ACTION_ROW_TOO_MANY_ITEMS",
                        f"{path}.components",
                        f"ActionRow has {len(children)} items; maximum is {MAX_ACTION_ROW_ITEMS}",
                    )
                if len(children) == 0:
                    self.error("EMPTY_ACTION_ROW", f"{path}.components", "ActionRow must not be empty")
                self.walk_list(children, f"{path}.components", "action_row")
        elif ctype == CONTAINER:
            children = comp.get("components")
            if not isinstance(children, list):
                self.error("INVALID_COMPONENTS", f"{path}.components", "Container requires a components list")
            else:
                if len(children) == 0:
                    self.error("EMPTY_CONTAINER", f"{path}.components", "Container must not be empty")
                self.walk_list(children, f"{path}.components", "container")
        elif ctype == SECTION:
            self._walk_section(comp, path)
        elif ctype == MEDIA_GALLERY:
            items = comp.get("items")
            if not isinstance(items, list):
                self.error("INVALID_ITEMS", f"{path}.items", "MediaGallery requires an items list")
            else:
                if len(items) == 0:
                    self.error("EMPTY_MEDIA_GALLERY", f"{path}.items", "MediaGallery requires 1-10 items")
                elif len(items) > MAX_MEDIA_GALLERY_ITEMS:
                    self.error(
                        "TOO_MANY_MEDIA_ITEMS",
                        f"{path}.items",
                        f"MediaGallery has {len(items)} items; maximum is {MAX_MEDIA_GALLERY_ITEMS}",
                    )
                for i, item in enumerate(items):
                    ipath = f"{path}.items[{i}]"
                    if not isinstance(item, dict) or not _media_url(item):
                        self.error("MISSING_MEDIA_URL", f"{ipath}.media.url", "MediaGallery item requires media.url")
        elif ctype in SELECT_TYPES:
            # Options are plain data, not nested components; nothing to walk.
            pass
        # All other types are leaves.

    def _check_nesting(self, ctype: int, path: str, context: str) -> None:
        if context == "action_row" and ctype not in _ACTION_ROW_CHILDREN:
            self.error(
                "INVALID_NESTING",
                path,
                f"component type {ctype} is not allowed inside an ActionRow",
            )
        elif context == "container" and ctype not in _CONTAINER_CHILDREN:
            if ctype == CONTAINER:
                self.error("INVALID_CONTAINER_NESTING", path, "Container cannot be nested inside a Container")
            else:
                self.error(
                    "INVALID_NESTING",
                    path,
                    f"component type {ctype} is not allowed directly inside a Container",
                )
        elif context == "section" and ctype != TEXT_DISPLAY:
            self.error("INVALID_SECTION_COMPONENT", path, "Section components must be TextDisplay")
        elif context == "top" and ctype in _TOP_LEVEL_DISALLOWED:
            self.error(
                "INVALID_NESTING",
                path,
                f"component type {ctype} must be inside an ActionRow"
                + (" or a Section accessory" if ctype in (BUTTON, THUMBNAIL) else ""),
            )
        # Container anywhere except top-level is invalid.
        if ctype == CONTAINER and context not in ("top",):
            # Already reported for container context; report once for others.
            if context != "container":
                self.error("INVALID_CONTAINER_NESTING", path, "Container is only allowed at the top level")

    def _walk_section(self, comp: dict, path: str) -> None:
        children = comp.get("components")
        if not isinstance(children, list):
            self.error("INVALID_COMPONENTS", f"{path}.components", "Section requires a components list")
            children = []
        if len(children) == 0:
            self.error(
                "SECTION_TOO_FEW_COMPONENTS",
                f"{path}.components",
                "Section requires 1-3 TextDisplay components",
            )
        elif len(children) > MAX_SECTION_COMPONENTS:
            self.error(
                "SECTION_TOO_MANY_COMPONENTS",
                f"{path}.components",
                f"Section has {len(children)} components; maximum is {MAX_SECTION_COMPONENTS}",
            )
        self.walk_list(children, f"{path}.components", "section")

        accessory = comp.get("accessory")
        if accessory is not None:
            apath = f"{path}.accessory"
            if not isinstance(accessory, dict):
                self.error("INVALID_ACCESSORY", apath, "Section accessory must be an object")
            else:
                atype = accessory.get("type")
                if atype not in (THUMBNAIL, BUTTON):
                    self.error(
                        "INVALID_ACCESSORY",
                        apath,
                        "Section accessory must be a Thumbnail or Button",
                    )
                # Walk as accessory context: reuse walk but suppress the
                # top-level / nesting complaint for Thumbnail/Button.
                self.total_components += 1
                if atype is None:
                    self.error("MISSING_TYPE", f"{apath}.type", "accessory is missing a type")
                elif atype not in COMPONENT_TYPES:
                    self.error("INVALID_COMPONENT_TYPE", f"{apath}.type", f"unknown component type {atype!r}")
                else:
                    self._count_text(accessory)
                    self._check_common(accessory, apath)


def validate_layout(components: Any) -> ValidationReport:
    """Validate a Components V2 layout.

    Args:
        components: A list of component dicts (the top-level layout).

    Returns:
        A :class:`ValidationReport` with counts and any issues found.
    """
    v = _Validator()
    if isinstance(components, dict):
        # Convenience: accept {"components": [...]} or a single component.
        if isinstance(components.get("components"), list) and "type" not in components:
            components = components["components"]
        elif "type" in components:
            components = [components]
        else:
            v.error("INVALID_LAYOUT", "components", "layout must be a list of components")
            components = []
    if not isinstance(components, list):
        v.error("INVALID_LAYOUT", "components", "layout must be a list of components")
        return ValidationReport(
            valid=False,
            total_components=v.total_components,
            total_text_chars=v.total_text_chars,
            issues=v.issues,
        )

    v.walk_list(components, "components", "top")

    if v.total_components > MAX_TOTAL_COMPONENTS:
        v.error(
            "TOO_MANY_COMPONENTS",
            "components",
            f"layout has {v.total_components} components; maximum is {MAX_TOTAL_COMPONENTS}",
        )
    if v.total_text_chars > MAX_TOTAL_TEXT_CHARS:
        v.error(
            "TEXT_TOO_LONG",
            "components",
            f"layout has {v.total_text_chars} text chars; maximum is {MAX_TOTAL_TEXT_CHARS}",
        )

    return ValidationReport(
        total_components=v.total_components,
        total_text_chars=v.total_text_chars,
        issues=v.issues,
    )


__all__ = ["ValidationIssue", "ValidationReport", "validate_layout"]
