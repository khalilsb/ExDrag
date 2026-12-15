"""Run or verify the ATR increment table. The engine is exdrag.studies.increments."""
import argparse
from pathlib import Path

import yaml

from exdrag.studies import increments as engine
from examples.atr42_inventory import INPUT

GRID = INPUT.with_name("atr42_increments.yaml")
OUTPUT = Path("results/atr42_increments")
verify = engine.verify


def run(out=OUTPUT, inventory_path=INPUT, grid_path=GRID):
    return engine.run(out, inventory_path, grid_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path)
    parser.add_argument("--grid", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    try:
        if args.verify:
            if args.inventory or args.grid or args.output:
                parser.error("Use --verify by itself")
            print(f"Verified {verify(args.verify)} grid points")
        else:
            out = args.output or OUTPUT
            result = run(out, args.inventory or INPUT, args.grid or GRID)
            print(f"Saved {len(result['increments'])} grid points in {out}")
    except (OSError, ValueError, KeyError, ArithmeticError, yaml.YAMLError) as exc:
        parser.error(str(exc))
