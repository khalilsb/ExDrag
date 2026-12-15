"""Run or verify the ATR one-group-at-a-time sensitivity study. The engine is exdrag.studies.sensitivity."""
import argparse
from pathlib import Path

import yaml

from exdrag.studies import sensitivity as engine
from examples.atr42_inventory import INPUT

OUTPUT = Path("results/atr42_sensitivity")
verify = engine.verify


def run(out=OUTPUT, path=INPUT):
    return engine.run(out, path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, nargs="?")
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--verify", type=Path, help="Check and replay the batch and rankings")
    args = parser.parse_args()
    try:
        if args.verify:
            if args.input or args.output:
                parser.error("Use --verify by itself")
            print(f"Verified {verify(args.verify)} cases and their sensitivity results")
        else:
            destination = args.output or OUTPUT
            result = run(destination, args.input or INPUT)
            print(f"Saved {len(result['rankings'])} tolerance rankings in {destination}")
    except (OSError, ValueError, KeyError, ArithmeticError, yaml.YAMLError) as exc:
        parser.error(str(exc))
