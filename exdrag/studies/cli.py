"""Command line for batch studies: exdrag-study {inventory,sensitivity,flow}."""
import argparse
from pathlib import Path

import yaml

from . import flow, inventory, sensitivity

ERRORS = (OSError, ValueError, KeyError, ArithmeticError, yaml.YAMLError)


def _parser():
    parser = argparse.ArgumentParser(prog="exdrag-study", description=__doc__)
    commands = parser.add_subparsers(dest="study", required=True)
    for name, help_text, inputs in (
        ("inventory", "Evaluate every phase and scenario of an inventory plan", ("plan",)),
        ("sensitivity", "Rank one-group-at-a-time tolerance changes", ("plan",)),
        ("flow", "Compare tolerance rankings under prescribed local-flow variants", ("plan", "flow")),
    ):
        sub = commands.add_parser(name, help=help_text, description=help_text)
        for item in inputs:
            sub.add_argument(item, type=Path, nargs="?", help=f"{item.capitalize()} YAML or JSON")
        sub.add_argument("-o", "--output", type=Path, help="Destination folder for a new study")
        sub.add_argument("--verify", type=Path, metavar="FOLDER", help="Check and replay a saved study")
    return parser


def main(argv=None):
    parser = _parser()
    args = parser.parse_args(argv)
    inputs = [args.plan] + ([args.flow] if args.study == "flow" else [])
    try:
        if args.verify:
            if any(inputs) or args.output:
                parser.error("Use --verify by itself")
            if args.study == "inventory":
                print(f"Verified {inventory.verify(args.verify)} inventory cases in {args.verify}")
            elif args.study == "sensitivity":
                print(f"Verified {sensitivity.verify(args.verify)} cases and their sensitivity results")
            else:
                print(f"Verified {flow.verify(args.verify)} local-flow study cases")
            return 0
        if not all(inputs) or args.output is None:
            parser.error("Supply the input files and -o OUTPUT, or --verify FOLDER")
        if args.study == "inventory":
            rows = inventory.run(args.output, args.plan)
            print(f"Saved {len(rows)} inventory cases in {args.output}")
        elif args.study == "sensitivity":
            result = sensitivity.run(args.output, args.plan)
            print(f"Saved {len(result['rankings'])} tolerance rankings in {args.output}")
        else:
            result = flow.run(args.output, args.plan, args.flow)
            print(f"Saved {len(result['rankings'])} tolerance rankings and local-flow diagnostics in {args.output}")
    except ERRORS as exc:
        parser.error(str(exc))
    return 0
