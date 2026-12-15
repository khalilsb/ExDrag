"""Run or verify the ATR local-flow sensitivity study. The engine is exdrag.studies.flow."""
import argparse
from pathlib import Path

import yaml

from exdrag.studies import flow as engine
from examples.atr42_inventory import INPUT

FLOW = INPUT.with_name("atr42_flow.yaml")
OUTPUT = Path("results/atr42_flow")
verify = engine.verify


def run(out=OUTPUT, inventory_path=INPUT, flow_path=FLOW):
    return engine.run(out, inventory_path, flow_path)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--inventory", type=Path)
    parser.add_argument("--flow", type=Path)
    parser.add_argument("-o", "--output", type=Path)
    parser.add_argument("--verify", type=Path)
    args = parser.parse_args()
    try:
        if args.verify:
            if args.inventory or args.flow or args.output:
                parser.error("Use --verify by itself")
            print(f"Verified {verify(args.verify)} local-flow study cases")
        else:
            out = args.output or OUTPUT
            result = run(out, args.inventory or INPUT, args.flow or FLOW)
            print(f"Saved {len(result['rankings'])} tolerance rankings and local-flow diagnostics in {out}")
    except (OSError, ValueError, KeyError, ArithmeticError, yaml.YAMLError) as exc:
        parser.error(str(exc))
