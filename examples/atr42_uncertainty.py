"""Run or verify the ATR uncertainty study. The engine is exdrag.studies.uncertainty."""
import argparse
from pathlib import Path

import yaml

from exdrag.studies import uncertainty as engine
from examples.atr42_inventory import INPUT

SPEC = INPUT.with_name("atr42_uncertainty.yaml")
OUTPUT = Path("results/atr42_uncertainty")
verify = engine.verify


def run(out=OUTPUT, inventory_path=INPUT, spec_path=SPEC):
    return engine.run(out, inventory_path, spec_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path)
    parser.add_argument("--spec", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    try:
        if args.verify:
            if args.inventory or args.spec or args.output:
                parser.error("Use --verify by itself")
            print(f"Verified {verify(args.verify)} uncertainty samples")
        else:
            out = args.output or OUTPUT
            result = run(out, args.inventory or INPUT, args.spec or SPEC)
            print(f"Saved {len(result['samples'])} uncertainty samples in {out}")
    except (OSError, ValueError, KeyError, ArithmeticError, yaml.YAMLError) as exc:
        parser.error(str(exc))
