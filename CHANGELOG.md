# Changelog

All notable changes to this project are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and the project aims
to follow [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [0.1.0] - 2026-12-24

### Added

- `validate_layout` offline validator for Discord Components V2 layouts,
  checking documented total/count/text limits, valid component types,
  ActionRow and Container nesting, Section rules (1–3 TextDisplay components
  plus an optional Thumbnail/Button accessory), MediaGallery item limits,
  Button link/non-link rules, select option caps, and `custom_id` length.
- `embed_to_v2` migrator converting classic embed dicts (title, description,
  color, fields, image, thumbnail, footer, url) into a Components V2
  Container layout.
- `render_html` self-contained, XSS-escaped Discord-dark-theme HTML preview
  and `render_text` terminal ASCII preview.
- `dc2kit` CLI with `validate`, `preview`, and `migrate` subcommands and
  exit codes 0 (valid/success), 1 (validation errors), 2 (I/O or JSON errors).
- Sample embed/layout files under `examples/` and a stdlib `unittest` suite.
- Typed, zero-dependency component builders (`text_display`, `separator`,
  `button`, `action_row`, `section`, `container`, `media_gallery`) returning
  valid Components V2 dicts and rejecting invalid arguments at build time,
  plus `paginate`, which renders a page of items as a Container with
  Previous / Page X of Y / Next buttons, clamped page bounds, and disabled
  navigation at the ends.
- PyPI Trusted Publishing workflow (`.github/workflows/publish.yml`) that
  builds the sdist and wheel on `v*` tag pushes and publishes via
  `pypa/gh-action-pypi-publish` with OIDC (`id-token: write`).
