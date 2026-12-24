"""Command line for batch studies: exdrag-study {check,template,import,inventory,sensitivity,flow,uncertainty,as-built,increments}."""
import argparse
from pathlib import Path

import yaml
from pydantic import ValidationError

from ..check import problems, report as report_check
from ..io import load_data
from . import as_built, flow, increments, inventory, sensitivity, uncertainty, workbook
from .check import check_plan

ERRORS = (OSError, ValueError, KeyError, ArithmeticError, yaml.YAMLError)
COMMANDS = (
    ("inventory", "Evaluate every phase and scenario of an inventory plan", ("plan",)),
    ("sensitivity", "Rank one-group-at-a-time tolerance changes", ("plan",)),
    ("flow", "Compare tolerance rankings under prescribed local-flow variants", ("plan", "flow")),
    ("uncertainty", "Sample declared metrology, measured, gauge, batch, operating-point and model uncertainty",
     ("plan", "spec")),
    ("as-built", "Rebuild the plan from measured readings and compare it with the drawing", ("plan", "measurements")),
    ("increments", "Tabulate the drag increment over a grid of flight conditions", ("plan", "grid")),
)


def _parser():
    parser = argparse.ArgumentParser(prog="exdrag-study", description=__doc__)
    commands = parser.add_subparsers(dest="study", required=True)
    help_text = "List every input error of an inventory plan without writing anything; exit 1 if any"
    commands.add_parser("check", help=help_text, description=help_text).add_argument(
        "plan", type=Path, help="Plan YAML or JSON")
    help_text = "Write blank input tables: a workbook for a name ending .xlsx, otherwise a folder of CSV files"
    sub = commands.add_parser("template", help=help_text, description=help_text)
    sub.add_argument("-o", "--output", type=Path, required=True, help="New .xlsx file or folder")
    help_text = "Read input tables into plan.yaml, after checking the plan; exit 1 and write nothing on any error"
    sub = commands.add_parser("import", help=help_text, description=help_text)
    sub.add_argument("tables", type=Path, help="An .xlsx workbook or a folder of CSV tables")
    sub.add_argument("-o", "--output", type=Path, required=True, help="Folder for plan.yaml and import.json")
    for name, help_text, inputs in COMMANDS:
        sub = commands.add_parser(name, help=help_text, description=help_text)
        for item in inputs:
            sub.add_argument(item, type=Path, nargs="?", help=f"{item.capitalize()} YAML or JSON")
        if name == "uncertainty":
            sub.add_argument("--measurements", type=Path, help="As-built measurements YAML or JSON, sampled as built")
        sub.add_argument("-o", "--output", type=Path, help="Destination folder for a new study")
        sub.add_argument("--verify", type=Path, metavar="FOLDER", help="Check and replay a saved study")
    return parser


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    if args.study == "check":
        return report_check(args.plan, *check_plan(args.plan))
    if args.study in ("template", "import"):
        try:
            if args.study == "template":
                workbook.write_template(args.output)
                print(f"Saved blank input tables in {args.output}")
                return 0
            found = workbook.import_plan(args.tables, args.output)
        except ERRORS as exc:
            parser.error(str(exc))
        code = report_check(args.tables, *found)
        if not code:
            print(f"Saved {args.output / 'plan.yaml'}")
        return code
    inputs = [getattr(args, item) for item in next(names for study, _, names in COMMANDS if study == args.study)]
    try:
        if args.verify:
            if any(inputs) or args.output or getattr(args, "measurements", None):
                parser.error("Use --verify by itself")
            if args.study == "inventory":
                print(f"Verified {inventory.verify(args.verify)} inventory cases in {args.verify}")
            elif args.study == "sensitivity":
                print(f"Verified {sensitivity.verify(args.verify)} cases and their sensitivity results")
            elif args.study == "flow":
                print(f"Verified {flow.verify(args.verify)} local-flow study cases")
            elif args.study == "as-built":
                print(f"Verified {as_built.verify(args.verify)} drawing and as-built cases")
            elif args.study == "increments":
                print(f"Verified {increments.verify(args.verify)} grid points")
            else:
                print(f"Verified {uncertainty.verify(args.verify)} uncertainty samples")
            return 0
        if not all(inputs) or args.output is None:
            parser.error("Supply the input files and -o OUTPUT, or --verify FOLDER")
        if args.study == "inventory":
            rows = inventory.run(args.output, args.plan)
            print(f"Saved {len(rows)} inventory cases in {args.output}")
        elif args.study == "sensitivity":
            result = sensitivity.run(args.output, args.plan)
            print(f"Saved {len(result['rankings'])} tolerance rankings in {args.output}")
        elif args.study == "flow":
            result = flow.run(args.output, args.plan, args.flow)
            print(f"Saved {len(result['rankings'])} tolerance rankings and local-flow diagnostics in {args.output}")
        elif args.study == "increments":
            result = increments.run(args.output, args.plan, args.grid)
            print(f"Saved {len(result['increments'])} grid points in {args.output}")
        elif args.study == "as-built":
            result = as_built.run(args.output, args.plan, args.measurements)
            print(f"Saved {as_built.record_counts(result)} and {len(result['summary'])} phases in "
                  f"{args.output}")
        else:
            result = uncertainty.run(args.output, args.plan, args.spec, args.measurements)
            print(f"Saved {len(result['samples'])} uncertainty samples in {args.output}")
    except ERRORS as exc:
        if args.plan and isinstance(exc, ValidationError) and exc.title == "Inventory":
            parser.error("\n".join(problems(exc, load_data(args.plan))))
        parser.error(str(exc))
    return 0
