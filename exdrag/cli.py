import argparse
import json
from .empirical import catalog
from pathlib import Path
import yaml
from .accounting import evaluate
from .io import load_case, write_results, verify_results
from .version import __version__


def display(value):
    return "n/a" if value is None else f"{value:.6f}"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Screen incremental aircraft drag by feature")
    parser.add_argument("case", nargs="?", type=Path, help="Case YAML or JSON")
    parser.add_argument("-o", "--output", type=Path, help="Results folder (default results/<case id>)")
    parser.add_argument("--strict", action="store_true", help="Return code 2 on incomplete scope")
    parser.add_argument("--version", action="version", version=f"ExDrag {__version__}")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--verify", type=Path, help="Check the saved files in a run folder")
    modes.add_argument("--archive", action="store_true", help="Require a new output directory")
    modes.add_argument("--catalog", action="store_true", help="Print the source database")
    args = parser.parse_args(argv)
    if (args.catalog or args.verify) and (args.case or args.output or args.strict):
        parser.error("Run --verify or --catalog by itself")
    if args.verify:
        try:
            report = verify_results(args.verify)
        except (OSError, ValueError, KeyError, TypeError) as exc:
            parser.error(str(exc))
        print(f"Verified files for {report['case']} / ExDrag {report['package_version']} / {report['coverage']}")
        return 0
    if args.catalog:
        print(json.dumps(catalog(), indent=2))
        return 0
    if args.case is None:
        parser.error("Supply a case path or --catalog")
    try:
        model = load_case(args.case)
        result = evaluate(model)
        output = args.output or Path("results") / result["case"]
        write_results(model, result, output, archive=args.archive)
    except (ValueError, OSError, yaml.YAMLError, ArithmeticError) as exc:
        parser.error(str(exc))
    print(f"{result['case']} / {result['baseline']}    {result['coverage']}")
    print(f"{'Feature':<27} {'Status':<14} {'N':>13} {'Counts':>13}")
    for r in result["rows"]:
        print(f"{r['id']:<27} {r['status']:<14} {display(r['force_N']):>13} {display(r['counts']):>13}")
        if r["status"] == "unresolved":
            print("    " + r["note"])
    for key in result["missing_effects"]:
        print(f"Missing expected effect {key}")
    print("Evaluated subtotal includes screening estimates where present.")
    for name in ("supplied", "screening", "evaluated_subtotal"):
        if result[name]:
            print(f"{name:<42} {display(result[name]['force_N']):>13} {display(result[name]['counts']):>13}")
    print(f"Files in {output}")
    return 2 if args.strict and result["coverage"] == "incomplete" else 0
