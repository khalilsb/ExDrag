"""Run or verify the expanded ATR-scale inventory study. The engine is exdrag.studies.inventory."""
import argparse
from pathlib import Path

import yaml

from exdrag.studies import inventory as engine
from exdrag.studies.common import write_csv
from exdrag.studies.inventory import STUDY_FILES, publish, render, summarize, verified_batch

INPUT = Path(__file__).resolve().parents[1] / "cases" / "atr42_inventory.yaml"
OUTPUT = Path("results/atr42_inventory")
verify_study = engine.verify

# The engine names stay importable from here for earlier scripts.
__all__ = ["INPUT", "OUTPUT", "run", "verify_study", "write_csv", "STUDY_FILES", "publish", "render",
           "summarize", "verified_batch"]


def run(out=OUTPUT, path=INPUT):
    return engine.run(out, path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, nargs="?")
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--verify", type=Path, help="Verify and replay a saved study")
    args = parser.parse_args()
    try:
        if args.verify:
            if args.input or args.output:
                parser.error("Use --verify by itself")
            print(f"Verified {verify_study(args.verify)} inventory cases in {args.verify}")
        else:
            output = args.output or OUTPUT
            print(f"Saved {len(run(output, args.input or INPUT))} inventory cases in {output}")
    except (ValueError, OSError, yaml.YAMLError, ArithmeticError, KeyError) as exc:
        parser.error(str(exc))
