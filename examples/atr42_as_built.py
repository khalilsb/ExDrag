"""Run or verify the ATR as-built study. The engine is exdrag.studies.as_built."""
import argparse
from pathlib import Path

import yaml

from exdrag.studies import as_built as engine
from examples.atr42_inventory import INPUT

MEASUREMENTS = INPUT.with_name("atr42_wing_measurements.yaml")
OUTPUT = Path("results/atr42_as_built")
verify = engine.verify


def run(out=OUTPUT, inventory_path=INPUT, measurements_path=MEASUREMENTS):
    return engine.run(out, inventory_path, measurements_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path)
    parser.add_argument("--measurements", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    try:
        if args.verify:
            if args.inventory or args.measurements or args.output:
                parser.error("Use --verify by itself")
            print(f"Verified {verify(args.verify)} drawing and as-built cases")
        else:
            out = args.output or OUTPUT
            result = run(out, args.inventory or INPUT, args.measurements or MEASUREMENTS)
            print(f"Saved {len(result['records'])} measured records and {len(result['summary'])} phases in {out}")
    except (OSError, ValueError, KeyError, ArithmeticError, yaml.YAMLError) as exc:
        parser.error(str(exc))
