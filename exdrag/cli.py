import argparse
import json
from .empirical import catalog
from pathlib import Path
import yaml
from .accounting import evaluate
from .check import check_case, report as report_check
from .io import load_case, load_data, write_results, verify_results
from .comparison import compare_saved, verify_comparison, write_comparison
from .version import __version__


def display(value):
    return "n/a" if value is None else f"{value:.6f}"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Screen incremental aircraft drag by feature")
    parser.add_argument("case", nargs="?", type=Path, help="Case YAML or JSON")
    parser.add_argument("-o", "--output", type=Path, help="Results folder (default results/<case id>)")
    parser.add_argument("--strict", action="store_true", help="Return code 2 on incomplete scope")
    parser.add_argument("--version", action="version", version=f"ExDrag {__version__}")
    parser.add_argument("--bridge", type=Path, help="Baseline counts and evidence for --compare")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--compare", type=Path, nargs=2, metavar=("BEFORE", "AFTER"),
                       help="Compare two verified runs by physical effect")
    modes.add_argument("--verify", type=Path, help="Check a saved run or comparison folder")
    modes.add_argument("--archive", action="store_true", help="Require a new output directory")
    modes.add_argument("--catalog", action="store_true", help="Print the source database")
    modes.add_argument("--check", action="store_true",
                       help="List every input error of a case without writing a run; exit 1 if any")
    args = parser.parse_args(argv)
    if args.bridge and not args.compare:
        parser.error("--bridge requires --compare")
    if args.check:
        if args.case is None or args.output or args.strict:
            parser.error("Supply one case after --check, without -o or --strict")
        return report_check(args.case, *check_case(args.case))
    if args.compare:
        if args.case:
            parser.error("Supply two run directories after --compare and no case")
        try:
            bridge = load_data(args.bridge) if args.bridge else None
            if args.bridge and bridge is None:
                raise ValueError("Empty baseline bridge")
            result = compare_saved(*args.compare, bridge=bridge)
            if args.output:
                write_comparison(result, args.output)
        except (OSError, ValueError, KeyError, TypeError, ArithmeticError, yaml.YAMLError) as exc:
            parser.error(str(exc))
        for side in ("before", "after"):
            run = result[side]
            print(f"{side} {run['case']} / {run['coverage']} / "
                  f"{len(run['unresolved'])} unresolved / {len(run['missing_effects'])} missing")
        for row in result["rows"]:
            if row["change"] not in ("unchanged", "unresolved", "included", "covered"):
                print(f"{row['effect']:<32} {row['change']:<24} {display(row['delta_counts'])} counts")
        if result["undeclared_conditions"]:
            print("Not checked, undeclared in both runs - " + ", ".join(result["undeclared_conditions"]))
        for reason in result["blockers"]:
            print(f"Aggregate withheld - {reason}")
        for key, label in (("matched_effect_delta", "Matched additions"),
                           ("fixed_scope_delta", "Fixed scope"),
                           ("reconstructed_delta", "Baseline plus evaluated additions")):
            delta = result[key]
            if delta and (key != "matched_effect_delta" or result["blockers"] or bridge):
                print(f"{label} (after - before)  {display(delta['force_N'])} N  "
                      f"{display(delta['counts'])} counts")
        incomplete = any(result[side]["coverage"] == "incomplete" for side in ("before", "after"))
        return 2 if args.strict and (incomplete or result["blockers"]) else 0
    if (args.catalog or args.verify) and (args.case or args.output or args.strict):
        parser.error("Run --verify or --catalog by itself")
    if args.verify:
        try:
            if (args.verify / "comparison.manifest.json").exists() and not (args.verify / "manifest.json").exists():
                report = verify_comparison(args.verify)
                print(f"Verified comparison files for {report['before']['case']} to {report['after']['case']}")
                return 0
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
        # The same lines as --check, named by feature. Falls back for an output failure.
        parser.error("\n".join(check_case(args.case)[0]) or str(exc))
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
