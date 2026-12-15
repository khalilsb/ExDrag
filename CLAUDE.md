# Working in ExDrag

ExDrag is a Python library and CLI for aircraft excrescence-drag buildups. Engineers compare its results across design revisions, production surveys and flight-test configurations for the life of a program. Every change must keep each difference in drag explainable.

## Orient

| Need | Read |
|---|---|
| What it does and how to run it | [README.md](README.md), [getting started](docs/guide/getting-started.md) |
| The equations | [Force accounting](docs/theory/accounting.md), [methods](docs/theory/methods.md), [flow and atmosphere](docs/theory/flow.md) |
| Where code goes | [Architecture](docs/development/architecture.md). `tests/test_layout.py` enforces the layers. |
| What is validated and what is planned | [Validation](docs/development/validation.md), [roadmap](docs/development/roadmap.md) |
| How to release | [CONTRIBUTING.md](CONTRIBUTING.md) |

Inspect the current changes before editing. Reproduce an issue with a small case. Before changing a numerical method, record the baseline, operating point, affected feature IDs, force basis, counts, coverage and software version.

## Implementation map

| Change | Start here | Verify downstream |
|---|---|---|
| Case field, ownership, component expansion | `exdrag/schema.py` | `Case.inventory()`, JSON schema, all example cases, replay |
| Flight condition | `exdrag/conditions.py` | Freestream check, `flight_state`, matching, plan validation |
| New physical effect | `exdrag/methods/` and one entry in `methods.LOCAL` | Native result, pressure and area basis, projection, method ID, source, domain refusals |
| Boundary layer or roughness | `boundary_layer.py`, `roughness.py`, `Station.resolved()` | Measured and analytic paths, units, thickness convention |
| CFD profile reduction | `profiles.py`, `ExtractedStation` in `studies/local_flow.py` | Closed-form profiles in `test_profiles.py`, rejection reasons in the ledger, `stations.csv` |
| Source data | `exdrag/data/empirical.json`, `empirical.py` | Catalog version, provenance, regression tests, packaged wheel |
| Summation and coverage | `accounting.py` | Totals, exclusions, partial results, zero-speed force, component keys |
| Matched-condition rule | `matching.py` | Saved comparisons, study deltas, flow variants |
| Exports and traceability | `io.py`, `artifacts.py`, `provenance.py`, `report.py`, `cli.py` | CSV, JSON, HTML, manifest, strict exit, replay |
| Batch studies | `exdrag/studies/` | Study manifests, nested replay, `exdrag-study --verify`, example runners |
| Documentation figure | `examples/figures.py` | `python -m examples.figures`, then `tests/test_docs.py` |

## Invariants

- SI internally. Positive streamwise force is drag. Keep negative increments. Add forces before normalizing on the aircraft reference area.
- A method returns the force on one item. Apply projection once and count once; `accounting.evaluate` applies the count. An installed drag-area delta uses freestream pressure directly.
- Keep each source's pressure, area, thickness definition, angle convention, flow regime and embedded physics together. Document interpolation and domain limits. Raise `Unsupported` for a valid feature outside the physics; use validation errors for malformed input.
- Missing values stay null. Only priced `add` rows enter subtotals. Keep external ownership, alternatives and unresolved reasons in the ledger.
- Effect keys are stable across revisions. Component scopes prefix local keys. Cooling circuits stay global. One row per transition strip and per cooling circuit.
- Comparison-only chart readings stay out of production lookups. New source data needs a traceable source, basis, geometry, domain, independent check and a new catalog version.
- No program names or program data in the library or the repository. Use synthetic or published-data examples.
- **Never rewrite a reference result merely to pass a test.** Regenerate `sample_outputs/` only for a stated reason, and quantify the change.
- Format changes switch everything over; no reader is kept for old case versions until controlled program data exist. Still prove that no drag value moved.

## Verify a change

```sh
python -m unittest discover -s tests
python -m exdrag cases/example_case.yaml --strict -o results/dev-lap           # 0.107427 counts
python -m exdrag cases/aircraft_inventory.yaml --strict -o results/dev-aircraft # exit 2, two open effects
python -m exdrag --verify results/dev-aircraft
pyflakes exdrag examples tests
```

On Windows, use `.venv/Scripts/python.exe`. Write experiments to `results/`, which is ignored.

For a refactor, prove outputs are unchanged: generate every study and reference case from the previous commit and from the working tree into separate folders and `diff -r` them. When a format change alters hashes, compare ledgers byte for byte and study tables value by value.

## Documentation

Docs are part of the change. Update them in the same commit as the code.

| Content | Place |
|---|---|
| How to use a feature | `docs/guide/` |
| Equations, bases, limits | `docs/theory/`, in LaTeX (`$...$`, `$$...$$`) |
| Results of an example study | `docs/examples/` |
| Design, validation evidence, plans | `docs/development/` |
| Index | `docs/README.md`. Add every new page. |

- Keep pages short and task-shaped: a one-line purpose, tables over prose, one worked example. Link instead of repeating.
- Every number in a doc must come from a run you can name. Check it before writing it.
- Figures are SVGs generated from the package by `examples/figures.py`. Never hand-edit them. Diagrams of flow and structure use Mermaid.
- `tests/test_docs.py` fails on a broken relative link or a stale figure.

## Summarize a change

State whether it affects a model, a datum, an input or only presentation. Give the numerical delta, the test evidence and remaining limitations. Tie release decisions and validation claims to the evidence.
