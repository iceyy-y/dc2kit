"""Allow ``python -m dc2kit`` in addition to the ``dc2kit`` console script."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
