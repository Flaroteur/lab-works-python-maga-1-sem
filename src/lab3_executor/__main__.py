"""Точка входа пакета: ``python -m lab3_executor submit|analyze|status|report ...``."""

import sys

from .cli import main

if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
