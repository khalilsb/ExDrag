# ExDrag project guidance for Codex

This is a Python regional-aircraft excrescence drag tool. Read START_HERE.md, README.md, docs/METHODS.md and docs/VALIDATION.md before changing the relevant methods. CLAUDE.md describes the existing solver and release checks. See ROADMAP.md for longer-term priorities.

## Current checkpoint

The drag methods and reference values are v0.4.0. Source reports 0.5.0.dev0 and reads case schema 0.2 only, with a typed `study.operating_point`. The first v0.5 development increment is examples/atr42_matrix.py with cases/atr42_matrix.yaml and tests/test_matrix.py. It adds three ISA points and three paired sensitivity scenarios. The reference results are in sample_outputs/atr42_matrix. The solver wheel predates these source-only studies. Run the examples from the repository root.

Use the project virtual environment. On Windows, substitute .venv\Scripts\python.exe for python. See START_HERE.md for setup.

```sh
python -m unittest discover -s tests
python -m examples.atr42_matrix
python -m exdrag --verify results/atr42_matrix/atr42.cruise.nominal
```

The initial checkpoint has 57 passing tests. The original nominal cruise screen is about 0.505392 counts with four unresolved effects. Preserve this fixture independently from expanded studies.

## Next development work

- Create a separate, reusable assembly inventory for the ATR-scale demonstrator. Begin with mirrored doors and access panels, then add wing, tail, cowling, gear and equipment groups. Add physical rows only when they have a defined scope. Document assumptions and avoid fabricated aircraft survey data.
- Use stable keys and preserve expected-effect inventories. Keep baseline ownership, unpriced rows and comparisons distinct. Compare changes only at matched conditions and report coverage changes separately.
- Use SI in the solver. Preserve native reference area and pressure, project forces and apply count once. Keep missing estimates null. Every new correlation needs a source, limits, independent calculation and rejection tests. Keep reference-only Hoerner picks out of active methods.
- Preserve public examples and keep actual program-specific inputs separate. Keep generated development runs in results/. Avoid replacing archived evidence to satisfy a test. Document numerical changes and remaining limitations.
