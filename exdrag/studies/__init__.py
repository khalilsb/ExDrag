"""Batch studies built on the case solver.

Inputs and analysis
- `plan`: versioned inventory plans, compiled to ordinary cases.
- `local_flow`: prescribed and supplied boundary-layer states by phase.
- `ranking`: isolated tolerance limits and their reconciliation.
- `sweep`: one dimension of one feature.

Runners, each with `run` and `verify`
- `inventory`: every operating point and scenario in a plan.
- `sensitivity`: ranked tolerance ranges.
- `flow`: the ranking repeated under each local-flow variant.

Run from the command line with `exdrag-study` or `python -m exdrag.studies`.
"""
from .common import compare, write_csv

__all__ = ["compare", "write_csv"]
