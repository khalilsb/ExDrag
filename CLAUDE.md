# Working in ExDrag

ExDrag is a Python engineering library and CLI. Engineers compare its results across aircraft design revisions, production surveys and flight-test configurations. Preserve the ability to explain each change in drag.

## Establish context

- Start with [README.md](README.md), [methods](docs/METHODS.md) and [validation status](docs/VALIDATION.md). Consult the [roadmap](ROADMAP.md) for planned capability. The original research plan includes proposals and historical aircraft assumptions.
- Inspect the current changes before editing. Keep program data, supplier material, raw scans and flight records in their approved project location. Use synthetic or redistributable examples for shared tests.
- Reproduce the issue with a small case. Record the baseline, operating point, affected feature IDs, force basis, counts, coverage and software version before changing a numerical method.

## Implementation map

See the [code layout](docs/ARCHITECTURE.md) for the layers and import direction. `tests/test_layout.py` enforces them.

| Change | Start here | Verify downstream |
|---|---|---|
| Case field, ownership, assembly expansion | `exdrag/schema.py` | `Case.inventory()`, JSON schema, all example cases and replay |
| New physical effect | `exdrag/methods/` and its dispatcher | Native result, pressure and area basis, projection, method ID, source, domain rejection |
| Boundary layer or roughness | `boundary_layer.py`, `roughness.py`, `Station.resolved()` | Measured and analytic paths, local units and thickness convention |
| Source data | `exdrag/data/empirical.json`, `empirical.py` | Catalog version, provenance, regression tests, packaged wheel |
| Summation and coverage | `accounting.py` | Totals, exclusions, partial results, zero-speed force and component keys |
| Exports and traceability | `io.py`, `provenance.py`, `report.py`, `cli.py` | CSV, JSON, HTML, manifest, strict exit and replay |
| Matched-condition rule | `matching.py` | Saved comparisons, study deltas and flow variants |
| Batch studies | `exdrag/studies/` | Study manifests, nested replay, `exdrag-study --verify` and the example runners |

## Invariants

- Use SI internally. Positive streamwise force means drag. Preserve negative increments. Add forces before normalizing on the aircraft reference area.
- Return a per-item force from a method. Apply projection exactly once and multiplicity exactly once. `accounting.evaluate` applies the count. An installed drag-area delta uses freestream pressure directly.
- Keep the source pressure, area, thickness definition, angle convention, flow regime and embedded physics together. Document interpolation and domain limits. Use `Unsupported` for a valid feature outside the available physics. Use input validation for malformed data.
- Preserve missing values as null. Include only evaluated `add` rows in subtotals. Preserve externally owned effects, alternative estimates and unresolved reasons in the audit trail.
- Keep effect keys stable across revisions. Component scopes prefix local keys. Cooling circuits remain global. Represent overlapping trips once per strip. Review combined installed deltas against their covered keys.
- Keep comparison-only chart readings out of production lookups. A change to source data needs a traceable source, basis, geometry, domain, independent check and updated catalog version.
- Preserve existing case compatibility where possible. Document migrations and quantify changes to archived examples. Never rewrite a reference result merely to pass a test.

## Verify a change

Run at the repository root in an environment with the package dependencies.

```sh
python -m unittest discover -s tests
python -m exdrag cases/example_case.yaml --strict -o results/dev-lap
python -m exdrag cases/aircraft_inventory.yaml -o results/dev-aircraft
python -m exdrag --verify results/dev-aircraft
```

The lap should give 0.107427 counts. The inventory example has two intentionally unresolved effects. For a coverage change, also run the inventory with `--strict` and confirm exit code 2. Use a dedicated output directory for experiments.

Follow [CONTRIBUTING.md](CONTRIBUTING.md) for schema, sample and wheel regeneration. Summarize the numerical delta, test evidence and remaining limitations. State whether a change affects a model, a datum, an input or only presentation. Keep release decisions and validation claims tied to the available evidence.
