"""Allow ``python -m kt`` as a shortcut for ``python -m kt.cli``."""

import sys

from .cli import main

if __name__ == "__main__":
    sys.exit(main())
