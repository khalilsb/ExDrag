"""Batch studies built on the case solver.

- `inventory`: evaluate an inventory plan at every operating point and scenario, with replay.
- `sensitivity`: rank isolated tolerance limits and reconcile combined scenarios.
- `flow`: repeat the sensitivity ranking under prescribed local-flow variants.

Run from the command line with `exdrag-study` or `python -m exdrag.studies`.
"""
from .common import compare, write_csv

__all__ = ["compare", "write_csv"]
