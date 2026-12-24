"""Tests for dc2kit.builders (stdlib unittest only)."""

import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

import dc2kit  # noqa: E402
from dc2kit import (  # noqa: E402
    action_row,
    button,
    container,
    media_gallery,
    paginate,
    section,
    separator,
    text_display,
    validate_layout,
)
from dc2kit.builders import paginate as builders_paginate  # noqa: E402
from dc2kit.constants import (  # noqa: E402
    ACTION_ROW,
    BUTTON,
    CONTAINER,
    MAX_BUTTON_LABEL_LEN,
    MAX_CUSTOM_ID_LEN,
    MAX_MEDIA_GALLERY_ITEMS,
    MAX_TEXT_DISPLAY_LEN,
    MEDIA_GALLERY,
    SECTION,
    SEPARATOR,
    TEXT_DISPLAY,
    THUMBNAIL,
)


def assert_valid(case, layout):
    report = validate_layout(layout)
    case.assertTrue(report.valid, report.issues)
    return report


def nav_buttons(paged):
    row = paged["components"][-1]
    assert row["type"] == ACTION_ROW
    return row["components"]  # Previous, Page X of Y, Next


class TestReExports(unittest.TestCase):
    def test_reexported_from_package(self):
        for name in ("text_display", "separator", "button", "action_row",
                     "section", "container", "media_gallery", "paginate"):
            self.assertIn(name, dc2kit.__all__)
            self.assertIs(getattr(dc2kit, name), globals()[name])
        self.assertIs(dc2kit.paginate, builders_paginate)


class TestTextDisplayAndSeparator(unittest.TestCase):
    def test_text_display_shape_and_round_trip(self):
        self.assertEqual(text_display("hi"), {"type": TEXT_DISPLAY, "content": "hi"})
        assert_valid(self, [text_display("hi")])
        assert_valid(self, [container(text_display("hi"))])

    def test_text_display_invalid(self):
        for bad in ("", None, 42, b"x"):
            with self.subTest(bad=bad), self.assertRaises((TypeError, ValueError)):
                text_display(bad)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            text_display("x" * (MAX_TEXT_DISPLAY_LEN + 1))
        assert_valid(self, [text_display("x" * MAX_TEXT_DISPLAY_LEN)])

    def test_separator_defaults_and_variants(self):
        self.assertEqual(separator(), {"type": SEPARATOR, "divider": True, "spacing": 1})
        self.assertEqual(separator(divider=False, spacing=2),
                         {"type": SEPARATOR, "divider": False, "spacing": 2})
        assert_valid(self, [container(text_display("a"), separator(), text_display("b"))])

    def test_separator_invalid(self):
        for kw in ({"spacing": 0}, {"spacing": 3}, {"spacing": "1"}, {"spacing": True}):
            with self.subTest(kw=kw), self.assertRaises((TypeError, ValueError)):
                separator(**kw)  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            separator(divider="yes")  # type: ignore[arg-type]


class TestButton(unittest.TestCase):
    def test_non_link_button(self):
        b = button("OK", custom_id="ok")
        self.assertEqual(b, {"type": BUTTON, "style": 1, "label": "OK", "custom_id": "ok"})
        assert_valid(self, [action_row(b)])
        self.assertTrue(button("OK", custom_id="ok", disabled=True)["disabled"])
        self.assertNotIn("disabled", button("OK", custom_id="ok"))

    def test_link_button(self):
        b = button("Docs", url="https://example.com", style=5)
        self.assertEqual(b["style"], 5)
        self.assertEqual(b["url"], "https://example.com")
        self.assertNotIn("custom_id", b)
        assert_valid(self, [action_row(b)])
        # url alone (default style) is promoted to a link button.
        self.assertEqual(button("Docs", url="https://example.com")["style"], 5)
        assert_valid(self, [action_row(button("Docs", url="https://example.com"))])

    def test_invalid_button_args(self):
        cases = [
            (("",), {"custom_id": "x"}),
            (("x" * (MAX_BUTTON_LABEL_LEN + 1),), {"custom_id": "x"}),
            (("OK",), {}),  # no custom_id and no url
            (("OK",), {"custom_id": ""}),
            (("OK",), {"custom_id": "x" * (MAX_CUSTOM_ID_LEN + 1)}),
            (("OK",), {"custom_id": "x", "style": 0}),
            (("OK",), {"custom_id": "x", "style": 6}),
            (("OK",), {"custom_id": "x", "style": "1"}),
            (("OK",), {"style": 5}),  # link style without url
            (("OK",), {"style": 5, "custom_id": "x"}),
            (("OK",), {"url": "https://e.com", "custom_id": "x"}),
            (("OK",), {"url": "https://e.com", "style": 5, "custom_id": "x"}),
            (("OK",), {"url": "https://e.com", "style": 2}),
            (("OK",), {"url": ""}),
            (("OK",), {"custom_id": "x", "disabled": "yes"}),
        ]
        for args, kw in cases:
            with self.subTest(args=args, kw=kw), self.assertRaises((TypeError, ValueError)):
                button(*args, **kw)  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            button(None, custom_id="x")  # type: ignore[arg-type]


class TestActionRowSectionContainerGallery(unittest.TestCase):
    def test_action_row(self):
        row = action_row(button("A", custom_id="a"), button("B", url="https://e.com", style=5))
        self.assertEqual(row["type"], ACTION_ROW)
        self.assertEqual(len(row["components"]), 2)
        assert_valid(self, [row])
        assert_valid(self, [container(row)])

    def test_action_row_invalid(self):
        with self.assertRaises(ValueError):
            action_row()
        with self.assertRaises(ValueError):
            action_row(*[button(str(i), custom_id=f"b{i}") for i in range(6)])
        with self.assertRaises((TypeError, ValueError)):
            action_row(text_display("nope"))  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            action_row("nope")  # type: ignore[arg-type]

    def test_section_from_strings_and_dicts(self):
        s = section("### Title", "body")
        self.assertEqual(s["type"], SECTION)
        self.assertEqual([c["content"] for c in s["components"]], ["### Title", "body"])
        assert_valid(self, [container(s)])
        s2 = section(text_display("a"), text_display("b"), text_display("c"))
        assert_valid(self, [s2])

    def test_section_accessory(self):
        thumb = {"type": THUMBNAIL, "media": {"url": "https://e.com/t.png"}}
        assert_valid(self, [section("hi", accessory=thumb)])
        assert_valid(self, [section("hi", accessory=button("Go", custom_id="go"))])
        # URL string accessory becomes a Thumbnail.
        s = section("hi", accessory="https://e.com/t.png")
        self.assertEqual(s["accessory"], thumb)
        assert_valid(self, [container(s)])

    def test_section_invalid(self):
        with self.assertRaises(ValueError):
            section()
        with self.assertRaises(ValueError):
            section("a", "b", "c", "d")
        with self.assertRaises(ValueError):
            section(separator())  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            section("hi", accessory=text_display("x"))
        with self.assertRaises((TypeError, ValueError)):
            section("hi", accessory=123)  # type: ignore[arg-type]

    def test_container(self):
        c = container(text_display("hi"), separator(), "plain string", accent_color=0xFF0000)
        self.assertEqual(c["type"], CONTAINER)
        self.assertEqual(c["accent_color"], 0xFF0000)
        self.assertEqual(c["components"][2]["content"], "plain string")
        assert_valid(self, [c])
        self.assertTrue(container("hi", spoiler=True)["spoiler"])
        self.assertNotIn("spoiler", container("hi"))
        self.assertNotIn("accent_color", container("hi"))

    def test_container_invalid(self):
        with self.assertRaises(ValueError):
            container()
        with self.assertRaises(ValueError):
            container(button("bare", custom_id="b"))  # Button needs an ActionRow
        with self.assertRaises(ValueError):
            container(container("nested"))
        for bad in (-1, 0x1000000, True, "red"):
            with self.subTest(bad=bad), self.assertRaises((TypeError, ValueError)):
                container("hi", accent_color=bad)  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            container("hi", spoiler="yes")  # type: ignore[arg-type]

    def test_media_gallery(self):
        g = media_gallery("https://e.com/a.png", "https://e.com/b.png")
        self.assertEqual(g["type"], MEDIA_GALLERY)
        self.assertEqual(g["items"][0], {"media": {"url": "https://e.com/a.png"}})
        assert_valid(self, [container(g)])
        # Dict forms are accepted too.
        assert_valid(self, [media_gallery({"media": {"url": "https://e.com/a.png"}})])
        assert_valid(self, [media_gallery(*[f"https://e.com/{i}.png" for i in range(10)])])

    def test_media_gallery_invalid(self):
        with self.assertRaises(ValueError):
            media_gallery()
        with self.assertRaises(ValueError):
            media_gallery(*[f"https://e.com/{i}.png" for i in range(MAX_MEDIA_GALLERY_ITEMS + 1)])
        with self.assertRaises(ValueError):
            media_gallery("")
        with self.assertRaises((TypeError, ValueError)):
            media_gallery(123)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            media_gallery({})  # type: ignore[arg-type]

    def test_composite_round_trip(self):
        layout = [container(
            section("### Title", "body", accessory="https://e.com/t.png"),
            separator(),
            text_display("middle"),
            media_gallery("https://e.com/a.png"),
            action_row(button("Go", custom_id="go"), button("Site", url="https://e.com", style=5)),
            accent_color=5793266,
        )]
        assert_valid(self, layout)


class TestPaginate(unittest.TestCase):
    ITEMS = [f"item {i}" for i in range(12)]  # 3 pages at page_size=5

    def texts(self, paged):
        return [c.get("content", "") for c in paged["components"] if c["type"] == TEXT_DISPLAY]

    def test_first_page(self):
        paged = paginate(self.ITEMS, page=0, page_size=5)
        self.assertEqual(paged["type"], CONTAINER)
        assert_valid(self, [paged])
        self.assertEqual(self.texts(paged), self.ITEMS[:5])
        prev_b, page_b, next_b = nav_buttons(paged)
        self.assertIn("Previous", prev_b["label"])
        self.assertTrue(prev_b.get("disabled", False))
        self.assertEqual(page_b["label"], "Page 1 of 3")
        self.assertTrue(page_b.get("disabled", False))
        self.assertIn("Next", next_b["label"])
        self.assertFalse(next_b.get("disabled", False))
        for b in (prev_b, page_b, next_b):
            self.assertTrue(b["custom_id"].startswith("dc2kit_page"))

    def test_middle_page(self):
        paged = paginate(self.ITEMS, page=1, page_size=5)
        assert_valid(self, [paged])
        self.assertEqual(self.texts(paged), self.ITEMS[5:10])
        prev_b, page_b, next_b = nav_buttons(paged)
        self.assertFalse(prev_b.get("disabled", False))
        self.assertEqual(page_b["label"], "Page 2 of 3")
        self.assertFalse(next_b.get("disabled", False))

    def test_last_page(self):
        paged = paginate(self.ITEMS, page=2, page_size=5)
        assert_valid(self, [paged])
        self.assertEqual(self.texts(paged), self.ITEMS[10:])
        prev_b, page_b, next_b = nav_buttons(paged)
        self.assertFalse(prev_b.get("disabled", False))
        self.assertEqual(page_b["label"], "Page 3 of 3")
        self.assertTrue(next_b.get("disabled", False))

    def test_bounds_clamping(self):
        hi = paginate(self.ITEMS, page=999, page_size=5)
        self.assertEqual(self.texts(hi), self.ITEMS[10:])
        self.assertEqual(nav_buttons(hi)[1]["label"], "Page 3 of 3")
        assert_valid(self, [hi])
        lo = paginate(self.ITEMS, page=-3, page_size=5)
        self.assertEqual(self.texts(lo), self.ITEMS[:5])
        self.assertEqual(nav_buttons(lo)[1]["label"], "Page 1 of 3")
        assert_valid(self, [lo])

    def test_empty_list(self):
        paged = paginate([])
        assert_valid(self, [paged])
        self.assertEqual(paged["type"], CONTAINER)
        self.assertTrue(self.texts(paged))  # placeholder text, not an empty container
        prev_b, page_b, next_b = nav_buttons(paged)
        self.assertEqual(page_b["label"], "Page 1 of 1")
        self.assertTrue(prev_b.get("disabled", False))
        self.assertTrue(next_b.get("disabled", False))

    def test_single_page_and_exact_multiple(self):
        paged = paginate(["a", "b"], page_size=5)
        assert_valid(self, [paged])
        self.assertEqual(nav_buttons(paged)[1]["label"], "Page 1 of 1")
        paged = paginate(list(range(10)), page=1, page_size=5)  # non-str items stringified
        assert_valid(self, [paged])
        self.assertEqual(self.texts(paged), ["5", "6", "7", "8", "9"])
        self.assertEqual(nav_buttons(paged)[1]["label"], "Page 2 of 2")
        self.assertTrue(nav_buttons(paged)[2].get("disabled", False))

    def test_title_and_custom_prefix(self):
        paged = paginate(self.ITEMS, page=0, page_size=5, title="Results", id_prefix="shop")
        assert_valid(self, [paged])
        self.assertEqual(self.texts(paged)[0], "### Results")
        for b in nav_buttons(paged):
            self.assertTrue(b["custom_id"].startswith("shop"))

    def test_dict_items(self):
        items = [text_display(f"row {i}") for i in range(3)]
        paged = paginate(items, page=0, page_size=2)
        assert_valid(self, [paged])
        self.assertEqual(self.texts(paged), ["row 0", "row 1"])
        self.assertEqual(nav_buttons(paged)[1]["label"], "Page 1 of 2")

    def test_invalid_paginate_args(self):
        with self.assertRaises(ValueError):
            paginate(self.ITEMS, page_size=0)
        with self.assertRaises(ValueError):
            paginate(self.ITEMS, page_size=-1)
        with self.assertRaises(TypeError):
            paginate(self.ITEMS, page_size="5")  # type: ignore[arg-type]
        with self.assertRaises(TypeError):
            paginate(self.ITEMS, page="1")  # type: ignore[arg-type]
        with self.assertRaises((TypeError, ValueError)):
            paginate("not-a-list")  # type: ignore[arg-type]
        with self.assertRaises((TypeError, ValueError)):
            paginate(None)  # type: ignore[arg-type]
        with self.assertRaises(ValueError):
            paginate(self.ITEMS, id_prefix="")
        with self.assertRaises(ValueError):
            paginate(self.ITEMS, id_prefix="x" * 200)
        with self.assertRaises((TypeError, ValueError)):
            paginate(self.ITEMS, title="")
        with self.assertRaises(ValueError):
            paginate([button("bare", custom_id="b")])  # not a Container child


if __name__ == "__main__":
    unittest.main()
