# ExDrag on Windows

Extract the archive to your Desktop. Open the resulting ExDrag folder containing pyproject.toml in a local Codex session. All files are local to the project. The v0.4.0 solver is unchanged. The v0.5 work is a source-only example, input file and tests.

## Preview or run

Open [the saved report](sample_outputs/atr42_matrix/index.html) without Python. To recalculate, use Python 3.10 or later and double-click Run_ExDrag.cmd. It creates a project virtual environment, installs the editable project from this folder and opens the new results. First setup needs access to a Python package index. Subsequent runs replace the generated matrix results. Keep any reviewed runs elsewhere.

The equivalent commands from the project root in PowerShell are

```powershell
py -3 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -e .
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m examples.atr42_matrix
Start-Process .\results\atr42_matrix\index.html
```

## Study inputs

Edit [atr42_matrix.yaml](cases/atr42_matrix.yaml) for altitude in feet, true airspeed in knots, ring thickness in mm and equivalent sand-grain roughness in micrometres. The example reads the [original case](cases/atr42_600.yaml) and retains its physical keys. It runs all combinations of phase and scenario. Each difference is relative to the nominal case in the same phase. The runner assumes the original station layout, freestream edge speeds and a 45 mm barrel layer. It recomputes the plate states at each point. The two varied dimensions change together. To isolate one, hold the other constant.

These are illustrative screening results. Only the published cruise reference and aircraft size come from ATR. The [reference notes](docs/ATR42.md) explain the four missing effects and limitations. The study does not model power, trim, lift changes or propeller wash. All nine points are partial inventories. The three scenarios are deterministic and have no probability interpretation.

## First local Codex task

> Review AGENTS.md and run the baseline tests. Initialize Git locally if needed and preserve a baseline before editing. Start the v0.5 inventory expansion with reusable door and access-panel templates, stable per-side effect IDs, explicit ownership and tests against manually expanded cases. Keep the original ATR case reproducible. Run the nine-case matrix and explain changes in coverage and drag by effect. Keep everything local.
