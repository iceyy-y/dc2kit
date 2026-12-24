"""Tests for dc2kit (stdlib unittest only)."""

import io
import json
import os
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "src"))

from dc2kit import (  # noqa: E402
    __version__,
    embed_to_v2,
    render_html,
    render_text,
    validate_layout,
)
from dc2kit.cli import main  # noqa: E402
from dc2kit.constants import (  # noqa: E402
    ACTION_ROW,
    BUTTON,
    CONTAINER,
    MAX_ACTION_ROW_ITEMS,
    MAX_BUTTON_LABEL_LEN,
    MAX_CUSTOM_ID_LEN,
    MAX_MEDIA_GALLERY_ITEMS,
    MAX_SELECT_OPTIONS,
    MAX_TEXT_DISPLAY_LEN,
    MAX_TOTAL_COMPONENTS,
    MAX_TOTAL_TEXT_CHARS,
    MEDIA_GALLERY,
    SECTION,
    SEPARATOR,
    STRING_SELECT,
    TEXT_DISPLAY,
    THUMBNAIL,
)


def text(content="hello"):
    return {"type": TEXT_DISPLAY, "content": content}


def button(label="OK", custom_id="ok", style=2, **kw):
    b = {"type": BUTTON, "style": style, "label": label}
    if custom_id is not None:
        b["custom_id"] = custom_id
    b.update(kw)
    return b


def action_row(*comps):
    return {"type": ACTION_ROW, "components": list(comps)}


def container(*comps):
    return {"type": CONTAINER, "components": list(comps)}


def codes(report):
    return {i.code for i in report.issues}


class TestConstantsAndVersion(unittest.TestCase):
    def test_version(self):
        self.assertEqual(__version__, "0.1.0")

    def test_limits(self):
        self.assertEqual(MAX_TOTAL_COMPONENTS, 40)
        self.assertEqual(MAX_TOTAL_TEXT_CHARS, 4000)
        self.assertEqual(MAX_ACTION_ROW_ITEMS, 5)
        self.assertEqual(MAX_SELECT_OPTIONS, 25)
        self.assertEqual(MAX_MEDIA_GALLERY_ITEMS, 10)
        self.assertEqual(MAX_BUTTON_LABEL_LEN, 80)
        self.assertEqual(MAX_CUSTOM_ID_LEN, 100)
        self.assertEqual(MAX_TEXT_DISPLAY_LEN, 4000)
        self.assertEqual((ACTION_ROW, BUTTON, STRING_SELECT, TEXT_DISPLAY), (1, 2, 3, 10))
        self.assertEqual((SECTION, THUMBNAIL, MEDIA_GALLERY, SEPARATOR, CONTAINER), (9, 11, 12, 14, 17))


class TestValidatorHappyPath(unittest.TestCase):
    def test_simple_text(self):
        r = validate_layout([text("hello")])
        self.assertTrue(r.valid)
        self.assertEqual(r.total_components, 1)
        self.assertEqual(r.total_text_chars, 5)
        self.assertEqual(r.issues, [])

    def test_container_with_section_gallery_and_row(self):
        layout = [
            container(
                {
                    "type": SECTION,
                    "components": [text("### Title"), text("body")],
                    "accessory": {"type": THUMBNAIL, "media": {"url": "https://e.com/t.png"}},
                },
                {"type": SEPARATOR, "divider": True, "spacing": 1},
                {"type": MEDIA_GALLERY, "items": [{"media": {"url": "https://e.com/a.png"}}]},
                action_row(
                    button(),
                    {"type": BUTTON, "style": 5, "label": "Docs", "url": "https://e.com"},
                ),
            )
        ]
        r = validate_layout(layout)
        self.assertTrue(r.valid, r.issues)
        # container + section + 2 text + thumbnail + separator + gallery + row + 2 buttons = 10
        self.assertEqual(r.total_components, 10)

    def test_select_in_action_row(self):
        layout = [action_row({"type": STRING_SELECT, "custom_id": "s", "placeholder": "pick",
                               "options": [{"label": "A", "value": "a"}]})]
        self.assertTrue(validate_layout(layout).valid)

    def test_empty_list_is_valid(self):
        # No components violates no documented maximum; counts are zero.
        r = validate_layout([])
        self.assertTrue(r.valid)
        self.assertEqual(r.total_components, 0)


class TestValidatorLimits(unittest.TestCase):
    def test_too_many_components(self):
        r = validate_layout([text("x")] * (MAX_TOTAL_COMPONENTS + 1))
        self.assertFalse(r.valid)
        self.assertIn("TOO_MANY_COMPONENTS", codes(r))
        self.assertEqual(r.total_components, MAX_TOTAL_COMPONENTS + 1)

    def test_exactly_max_components_ok(self):
        self.assertTrue(validate_layout([text("x")] * MAX_TOTAL_COMPONENTS).valid)

    def test_total_text_too_long(self):
        # Many individually-legal TextDisplays whose sum exceeds the total.
        layout = [text("y" * 1000) for _ in range(5)]
        r = validate_layout(layout)
        self.assertFalse(r.valid)
        self.assertIn("TEXT_TOO_LONG", codes(r))
        self.assertEqual(r.total_text_chars, 5000)

    def test_text_display_too_long(self):
        r = validate_layout([text("y" * (MAX_TEXT_DISPLAY_LEN + 1))])
        self.assertFalse(r.valid)
        self.assertIn("TEXT_DISPLAY_TOO_LONG", codes(r))

    def test_invalid_type_and_missing_type(self):
        self.assertIn("INVALID_COMPONENT_TYPE", codes(validate_layout([{"type": 999, "content": "x"}])))
        self.assertIn("MISSING_TYPE", codes(validate_layout([{"content": "x"}])))

    def test_non_list_layout(self):
        self.assertFalse(validate_layout("nope").valid)
        self.assertFalse(validate_layout(42).valid)
        self.assertFalse(validate_layout([["not-a-dict"]]).valid)

    def test_missing_text_content(self):
        self.assertIn("MISSING_CONTENT", codes(validate_layout([{"type": TEXT_DISPLAY}])))
        self.assertIn("MISSING_CONTENT", codes(validate_layout([text("")])))


class TestValidatorNesting(unittest.TestCase):
    def test_action_row_too_many_items(self):
        r = validate_layout([action_row(*[button(custom_id=f"b{i}") for i in range(6)])])
        self.assertFalse(r.valid)
        self.assertIn("ACTION_ROW_TOO_MANY_ITEMS", codes(r))

    def test_action_row_five_items_ok(self):
        r = validate_layout([action_row(*[button(custom_id=f"b{i}") for i in range(5)])])
        self.assertTrue(r.valid, r.issues)

    def test_action_row_rejects_text_display_and_container(self):
        self.assertIn("INVALID_NESTING", codes(validate_layout([action_row(text())])))
        r = validate_layout([action_row(container(text()))])
        self.assertFalse(r.valid)
        self.assertTrue(codes(r) & {"INVALID_NESTING", "INVALID_CONTAINER_NESTING"})

    def test_action_row_rejects_action_row(self):
        r = validate_layout([action_row(action_row(button()))])
        self.assertFalse(r.valid)
        self.assertIn("INVALID_NESTING", codes(r))

    def test_container_inside_container(self):
        r = validate_layout([container(container(text()))])
        self.assertFalse(r.valid)
        self.assertIn("INVALID_CONTAINER_NESTING", codes(r))

    def test_container_rejects_bare_button(self):
        r = validate_layout([container(button())])
        self.assertFalse(r.valid)
        self.assertIn("INVALID_NESTING", codes(r))

    def test_bare_button_at_top_level(self):
        r = validate_layout([button()])
        self.assertFalse(r.valid)
        self.assertIn("INVALID_NESTING", codes(r))

    def test_empty_action_row_and_container(self):
        self.assertIn("EMPTY_ACTION_ROW", codes(validate_layout([action_row()])))
        self.assertIn("EMPTY_CONTAINER", codes(validate_layout([container()])))


class TestValidatorSectionAndGallery(unittest.TestCase):
    def section(self, comps, accessory=None):
        s = {"type": SECTION, "components": comps}
        if accessory is not None:
            s["accessory"] = accessory
        return s

    def test_section_ok_with_thumbnail_and_button_accessory(self):
        thumb = {"type": THUMBNAIL, "media": {"url": "https://e.com/t.png"}}
        self.assertTrue(validate_layout([self.section([text()], thumb)]).valid)
        self.assertTrue(validate_layout([self.section([text(), text(), text()], button())]).valid)
        self.assertTrue(validate_layout([self.section([text()])]).valid)

    def test_section_zero_components(self):
        r = validate_layout([self.section([])])
        self.assertFalse(r.valid)
        self.assertIn("SECTION_TOO_FEW_COMPONENTS", codes(r))

    def test_section_too_many_components(self):
        r = validate_layout([self.section([text() for _ in range(4)])])
        self.assertFalse(r.valid)
        self.assertIn("SECTION_TOO_MANY_COMPONENTS", codes(r))

    def test_section_rejects_non_text_component(self):
        r = validate_layout([self.section([{"type": SEPARATOR}])])
        self.assertFalse(r.valid)
        self.assertTrue(codes(r) & {"INVALID_SECTION_COMPONENT", "INVALID_NESTING"})

    def test_section_rejects_bad_accessory(self):
        r = validate_layout([self.section([text()], text("acc"))])
        self.assertFalse(r.valid)
        self.assertIn("INVALID_ACCESSORY", codes(r))

    def test_media_gallery_limits(self):
        def gallery(n):
            return {"type": MEDIA_GALLERY,
                    "items": [{"media": {"url": f"https://e.com/{i}.png"}} for i in range(n)]}

        self.assertTrue(validate_layout([gallery(1)]).valid)
        self.assertTrue(validate_layout([gallery(MAX_MEDIA_GALLERY_ITEMS)]).valid)
        r = validate_layout([gallery(MAX_MEDIA_GALLERY_ITEMS + 1)])
        self.assertFalse(r.valid)
        self.assertIn("TOO_MANY_MEDIA_ITEMS", codes(r))
        r0 = validate_layout([gallery(0)])
        self.assertFalse(r0.valid)
        self.assertIn("EMPTY_MEDIA_GALLERY", codes(r0))

    def test_media_gallery_missing_url(self):
        r = validate_layout([{"type": MEDIA_GALLERY, "items": [{}]}])
        self.assertFalse(r.valid)
        self.assertIn("MISSING_MEDIA_URL", codes(r))


class TestValidatorButtonsAndSelects(unittest.TestCase):
    def test_link_button_requires_url(self):
        r = validate_layout([action_row({"type": BUTTON, "style": 5, "label": "go"})])
        self.assertFalse(r.valid)
        self.assertIn("MISSING_URL", codes(r))

    def test_link_button_forbids_custom_id(self):
        r = validate_layout([action_row(button(style=5, url="https://e.com"))])
        self.assertFalse(r.valid)
        self.assertIn("LINK_BUTTON_CUSTOM_ID", codes(r))

    def test_link_button_ok(self):
        r = validate_layout([action_row(button(style=5, custom_id=None, url="https://e.com"))])
        self.assertTrue(r.valid, r.issues)

    def test_non_link_button_requires_custom_id(self):
        r = validate_layout([action_row(button(custom_id=None))])
        self.assertFalse(r.valid)
        self.assertIn("MISSING_CUSTOM_ID", codes(r))

    def test_button_label_too_long(self):
        r = validate_layout([action_row(button(label="x" * (MAX_BUTTON_LABEL_LEN + 1)))])
        self.assertFalse(r.valid)
        self.assertIn("BUTTON_LABEL_TOO_LONG", codes(r))
        ok = validate_layout([action_row(button(label="x" * MAX_BUTTON_LABEL_LEN))])
        self.assertTrue(ok.valid, ok.issues)

    def test_custom_id_too_long(self):
        r = validate_layout([action_row(button(custom_id="x" * (MAX_CUSTOM_ID_LEN + 1)))])
        self.assertFalse(r.valid)
        self.assertIn("CUSTOM_ID_TOO_LONG", codes(r))

    def test_select_too_many_options(self):
        opts = [{"label": f"o{i}", "value": str(i)} for i in range(MAX_SELECT_OPTIONS + 1)]
        r = validate_layout([action_row({"type": STRING_SELECT, "custom_id": "s", "options": opts})])
        self.assertFalse(r.valid)
        self.assertIn("TOO_MANY_OPTIONS", codes(r))
        ok_opts = opts[:MAX_SELECT_OPTIONS]
        self.assertTrue(validate_layout([action_row(
            {"type": STRING_SELECT, "custom_id": "s", "options": ok_opts})]).valid)

    def test_issue_fields(self):
        r = validate_layout([{"type": 999}])
        issue = r.issues[0]
        self.assertEqual(issue.severity, "error")
        self.assertTrue(issue.code)
        self.assertTrue(issue.path)
        self.assertTrue(issue.message)


FULL_EMBED = {
    "title": "Deploy complete",
    "description": "Version 1.2.0 is now live.",
    "color": 5793266,
    "url": "https://example.com/releases/1.2.0",
    "thumbnail": {"url": "https://example.com/thumb.png"},
    "image": {"url": "https://example.com/shot.png"},
    "fields": [
        {"name": "Environment", "value": "production", "inline": True},
        {"name": "Region", "value": "eu-west-1", "inline": True},
    ],
    "footer": {"text": "example footer"},
}


def flatten(comps):
    out = []
    for c in comps:
        out.append(c)
        out.extend(flatten(c.get("components", []) if isinstance(c.get("components"), list) else []))
        acc = c.get("accessory")
        if isinstance(acc, dict):
            out.append(acc)
    return out


class TestMigrate(unittest.TestCase):
    def test_full_embed(self):
        v2 = embed_to_v2(FULL_EMBED)
        self.assertEqual(len(v2), 1)
        cont = v2[0]
        self.assertEqual(cont["type"], CONTAINER)
        self.assertEqual(cont["accent_color"], 5793266)
        flat = flatten(v2)
        types = [c.get("type") for c in flat]
        self.assertIn(SECTION, types)
        self.assertIn(THUMBNAIL, types)
        self.assertIn(SEPARATOR, types)
        self.assertIn(MEDIA_GALLERY, types)
        section = next(c for c in flat if c.get("type") == SECTION)
        self.assertEqual(section["accessory"]["media"]["url"], "https://example.com/thumb.png")
        texts = [c.get("content", "") for c in flat if c.get("type") == TEXT_DISPLAY]
        self.assertTrue(any("Deploy complete" in t for t in texts))
        self.assertTrue(any("Version 1.2.0" in t for t in texts))
        self.assertTrue(any("Environment" in t and "production" in t for t in texts))
        self.assertTrue(any(t.startswith("-#") and "example footer" in t for t in texts))
        gallery = next(c for c in flat if c.get("type") == MEDIA_GALLERY)
        self.assertEqual(gallery["items"][0]["media"]["url"], "https://example.com/shot.png")

    def test_round_trip_validates(self):
        for embed in (FULL_EMBED, {"title": "Hi"}, {"description": "only text"},
                      {"title": "T", "footer": {"text": "f"}},
                      {"thumbnail": {"url": "https://e.com/t.png"}},
                      {"image": {"url": "https://e.com/i.png"}}, {}):
            with self.subTest(embed=embed):
                report = validate_layout(embed_to_v2(embed))
                self.assertTrue(report.valid, (embed, report.issues))

    def test_no_thumbnail_no_section(self):
        v2 = embed_to_v2({"title": "Hi", "description": "body"})
        types = [c.get("type") for c in flatten(v2)]
        self.assertNotIn(SECTION, types)
        self.assertNotIn(THUMBNAIL, types)

    def test_string_shapes_and_hex_color(self):
        v2 = embed_to_v2({"title": "T", "color": "#ff0000", "image": "https://e.com/i.png",
                          "thumbnail": "https://e.com/t.png", "footer": "plain footer"})
        cont = v2[0]
        self.assertEqual(cont["accent_color"], 0xFF0000)
        self.assertTrue(validate_layout(v2).valid)

    def test_non_dict_rejected(self):
        with self.assertRaises(TypeError):
            embed_to_v2(["nope"])  # type: ignore[arg-type]

    def test_sample_files(self):
        root = Path(__file__).resolve().parent.parent
        embed = json.loads((root / "examples" / "sample_embed.json").read_text())
        sample_v2 = json.loads((root / "examples" / "sample_v2.json").read_text())
        self.assertTrue(validate_layout(sample_v2).valid)
        self.assertTrue(validate_layout(embed_to_v2(embed)).valid)


class TestPreview(unittest.TestCase):
    LAYOUT = [
        container(
            text("### Title\nsome **bold** and *italic* and `code`\n-# subtext here"),
            {"type": SEPARATOR, "divider": True, "spacing": 1},
            {"type": MEDIA_GALLERY, "items": [{"media": {"url": "https://e.com/a.png"}}]},
            action_row(button(label="Go"), {"type": BUTTON, "style": 5, "label": "Site", "url": "https://e.com"}),
        )
    ]

    def test_html_structure(self):
        html_doc = render_html(self.LAYOUT)
        self.assertIn("<!DOCTYPE html>", html_doc)
        self.assertIn("Discord Components V2 Preview", html_doc)
        self.assertIn("<strong>bold</strong>", html_doc)
        self.assertIn("<em>italic</em>", html_doc)
        self.assertIn("<code>code</code>", html_doc)
        self.assertIn("<h3>", html_doc)
        self.assertIn("subtext here", html_doc)
        self.assertIn("https://e.com/a.png", html_doc)
        self.assertIn("Go", html_doc)

    def test_html_escapes_xss(self):
        evil = [text('<script>alert("xss")</script>'), text("[click](javascript:alert(1))")]
        out = render_html(evil, title="<script>x</script>")
        self.assertNotIn("<script>alert", out)
        self.assertNotIn("javascript:", out)
        self.assertIn("&lt;script&gt;", out)

    def test_html_custom_title_escaped(self):
        out = render_html([], title='My <b>Title</b> & "quotes"')
        self.assertIn("My &lt;b&gt;Title&lt;/b&gt;", out)
        self.assertNotIn("<b>Title</b>", out.split("<style>")[0].split("<title>")[1].split("</title>")[0])

    def test_html_link_and_headings(self):
        out = render_html([text("# H1\n## H2\n[docs](https://example.com)")])
        self.assertIn("<h1>", out)
        self.assertIn("<h2>", out)
        self.assertIn('<a href="https://example.com">docs</a>', out)

    def test_html_section_file_select(self):
        layout = [
            {"type": SECTION, "components": [text("hi")],
             "accessory": {"type": THUMBNAIL, "media": {"url": "https://e.com/t.png"}}},
            {"type": 13, "file": {"url": "https://e.com/f.txt", "filename": "f.txt"}},
            action_row({"type": STRING_SELECT, "custom_id": "s", "placeholder": "pick",
                        "options": [{"label": "A", "value": "a"}]}),
        ]
        out = render_html(layout)
        self.assertIn("https://e.com/t.png", out)
        self.assertIn("f.txt", out)
        self.assertIn("<select", out)
        self.assertIn("pick", out)

    def test_text_rendering(self):
        out = render_text(self.LAYOUT)
        self.assertIn("Container", out)
        self.assertIn("### Title", out)
        self.assertIn("-"*10, out)  # separator line
        self.assertIn("[image: https://e.com/a.png]", out)
        self.assertIn("[Go]", out)
        self.assertIn("Site", out)

    def test_text_thumbnail_and_file(self):
        layout = [
            {"type": SECTION, "components": [text("hi")],
             "accessory": {"type": THUMBNAIL, "media": {"url": "https://e.com/t.png"}}},
            {"type": 13, "file": {"url": "https://e.com/f.txt", "filename": "f.txt"}},
        ]
        out = render_text(layout)
        self.assertIn("[thumbnail: https://e.com/t.png]", out)
        self.assertIn("[file: f.txt]", out)


class TestCLI(unittest.TestCase):
    def run_cli(self, argv):
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(argv)
        return code, out.getvalue(), err.getvalue()

    def _write(self, content, suffix=".json"):
        fd, path = tempfile.mkstemp(suffix=suffix)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(content if isinstance(content, str) else json.dumps(content))
        self.addCleanup(lambda: os.path.exists(path) and os.unlink(path))
        return path

    def test_validate_valid_exit_0(self):
        path = self._write([text("ok")])
        code, out, _ = self.run_cli(["validate", path])
        self.assertEqual(code, 0)
        self.assertIn("OK", out)

    def test_validate_invalid_exit_1(self):
        path = self._write([{"type": 999}])
        code, out, _ = self.run_cli(["validate", path])
        self.assertEqual(code, 1)
        self.assertIn("INVALID_COMPONENT_TYPE", out)

    def test_validate_missing_file_exit_2(self):
        code, _, err = self.run_cli(["validate", "/nonexistent/nope.json"])
        self.assertEqual(code, 2)
        self.assertTrue(err.strip())

    def test_validate_bad_json_exit_2(self):
        path = self._write("{not json")
        code, _, err = self.run_cli(["validate", path])
        self.assertEqual(code, 2)
        self.assertTrue(err.strip())

    def test_migrate_stdout_and_out_file(self):
        path = self._write(FULL_EMBED)
        code, out, _ = self.run_cli(["migrate", path])
        self.assertEqual(code, 0)
        layout = json.loads(out)
        self.assertTrue(validate_layout(layout).valid)

        out_path = self._write("", suffix=".json")
        code, _, _ = self.run_cli(["migrate", path, "--out", out_path])
        self.assertEqual(code, 0)
        self.assertTrue(validate_layout(json.loads(Path(out_path).read_text())).valid)

    def test_migrate_bad_json_exit_2(self):
        path = self._write("[1,2]")
        code, _, _ = self.run_cli(["migrate", path])
        self.assertEqual(code, 2)

    def test_preview_html_and_text_and_out(self):
        path = self._write([text("hello **world**")])
        code, out, _ = self.run_cli(["preview", path])
        self.assertEqual(code, 0)
        self.assertIn("<strong>world</strong>", out)

        code, out, _ = self.run_cli(["preview", path, "--format", "text"])
        self.assertEqual(code, 0)
        self.assertIn("hello **world**", out)

        out_path = self._write("", suffix=".html")
        code, _, _ = self.run_cli(["preview", path, "--out", out_path])
        self.assertEqual(code, 0)
        self.assertIn("hello", Path(out_path).read_text())

    def test_preview_missing_file_exit_2(self):
        code, _, _ = self.run_cli(["preview", "/nonexistent/nope.json"])
        self.assertEqual(code, 2)

    def test_no_subcommand_exit_2(self):
        code, _, _ = self.run_cli([])
        self.assertEqual(code, 2)


if __name__ == "__main__":
    unittest.main()
