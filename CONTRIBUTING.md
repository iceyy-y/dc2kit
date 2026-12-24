# Contributing

Thanks for your interest in dc2kit.

## Setup

```bash
git clone https://github.com/LunarDevelopment1/dc2kit.git
cd dc2kit
pip install -e .
PYTHONPATH=src python3 -m unittest discover -s tests -v
```

Python 3.10+ is required. dc2kit has zero runtime dependencies — please keep
it that way; standard-library-only contributions are preferred.

## Guidelines

- Keep changes focused and small; open an issue first for larger features.
- Add or update tests in `tests/test_dc2kit.py` for any behavior change.
- Match the existing style (typed, stdlib-only, no new dependencies).
- Run the full test suite and the CLI smoke checks before submitting:
  `dc2kit validate examples/sample_v2.json`,
  `dc2kit migrate examples/sample_embed.json`, and
  `dc2kit preview examples/sample_v2.json --format text`.
- Update `CHANGELOG.md` under an "Unreleased" heading for user-visible changes.

## Reporting bugs

Open an issue with the dc2kit version, Python version, the smallest JSON input
that reproduces the problem, and the expected vs. actual output. Never include
Discord tokens or other secrets in reports.
