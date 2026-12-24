# dc2kit

Offline Discord Components V2 tooling: a validator, an embed-to-V2 migrator,
and a token-free HTML/terminal preview CLI. Zero runtime dependencies, no
network calls, no Discord token required.

## Install

```bash
pip install dc2kit
# or, from a checkout:
pip install -e .
```

Requires Python 3.10+. The package has no required runtime dependencies.

## Quickstart

```bash
# Validate a Components V2 layout
dc2kit validate examples/sample_v2.json

# Convert a classic embed to Components V2
dc2kit migrate examples/sample_embed.json --out v2.json

# Preview as an HTML page, or as terminal text
dc2kit preview examples/sample_v2.json --out preview.html
dc2kit preview examples/sample_v2.json --format text
```

Exit codes: `0` valid/success, `1` validation errors, `2` I/O or JSON errors.

## CLI usage

```
dc2kit validate <file.json>
dc2kit preview <file.json> [--out preview.html | --format text]
dc2kit migrate <embed.json> [--out v2.json]
```

`validate` accepts a JSON list of components, a `{"components": [...]}` object,
or a single component object. `preview` defaults to HTML on stdout;
`--format text` prints an ASCII preview for the terminal. `migrate` prints the
converted layout to stdout unless `--out` is given.

## Library API

```python
from dc2kit import validate_layout, embed_to_v2, render_html, render_text

layout = [
    {"type": 10, "content": "Hello **world**"},
    {
        "type": 1,
        "components": [
            {"type": 2, "style": 5, "label": "Docs", "url": "https://example.com"},
        ],
    },
]

report = validate_layout(layout)
print(report.valid, report.total_components, report.total_text_chars)
for issue in report.issues:
    print(issue.severity, issue.code, issue.path, issue.message)

embed = {
    "title": "Deploy complete",
    "description": "Version 1.2.0 is live.",
    "color": 5793266,
    "thumbnail": {"url": "https://example.com/thumb.png"},
    "image": {"url": "https://example.com/shot.png"},
    "fields": [{"name": "Region", "value": "eu-west-1", "inline": True}],
    "footer": {"text": "example"},
}
v2 = embed_to_v2(embed)          # -> list[dict] with one Container
print(validate_layout(v2).valid)  # True for well-formed embeds

html_page = render_html(v2)      # self-contained, XSS-escaped preview
terminal = render_text(v2)       # plain-text preview
```

## Builders & Pagination

Typed, zero-dependency builders return plain Components V2 dicts (and raise
`ValueError`/`TypeError` on invalid arguments instead of emitting an invalid
layout):

```python
from dc2kit import (
    action_row, button, container, media_gallery, paginate,
    section, separator, text_display, validate_layout,
)

layout = [container(
    section("### Hello", "Built with dc2kit"),
    separator(),
    media_gallery("https://example.com/shot.png"),
    action_row(
        button("OK", custom_id="ok"),
        button("Docs", url="https://example.com", style=5),
    ),
    accent_color=5793266,
)]
assert validate_layout(layout).valid

# Paginated Container with Previous / Page X of Y / Next buttons.
# `page` is clamped into range; nav buttons disable at the bounds.
paged = paginate([f"Item {i}" for i in range(12)], page=1, page_size=5, title="Results")
assert validate_layout([paged]).valid
```

Builders: `text_display`, `separator`, `button`, `action_row`, `section`,
`container`, `media_gallery`, `paginate`. `section`/`container` also accept
plain strings where a TextDisplay is expected; a `section` accessory may be a
Thumbnail/Button dict or a thumbnail URL string.

## Scope

In scope (v0.1.0): offline validation of the documented component types and
limits (40 components / 4000 text chars totals, ActionRow/Section/
MediaGallery/Button/Select rules), embed → Container conversion, and
best-effort HTML/terminal rendering of the supported markdown subset
(headings, `-#` subtext, bold, italic, inline code, links).

Out of scope: sending messages to Discord, REST/WebSocket API calls, token
handling, and guaranteeing acceptance by Discord — the validator checks the
documented rules offline and may lag upstream Discord changes. HTML preview
is an approximation for local review, not a pixel-perfect Discord clone.

## Development

```bash
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

## License

MIT. See [LICENSE](LICENSE).
