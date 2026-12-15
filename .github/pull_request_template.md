## What and why

<!-- One or two sentences. Link the issue or roadmap item. -->

## Numerical impact

- [ ] None: presentation, docs or structure only. Outputs proven unchanged (state how).
- [ ] Model, datum or input change. Give the before and after counts, the affected effects and the reason.

<!-- If any file in sample_outputs/ changed, say which and why. Never regenerate a reference result to make a test pass. -->

## Checks

- [ ] `python -m unittest discover -s tests` passes
- [ ] `pyflakes exdrag examples tests` is clean
- [ ] Docs updated in this change (guide, theory, examples or development), and new pages added to `docs/README.md`
- [ ] Figures rebuilt with `python -m examples.figures` if a plotted model changed
- [ ] Changelog line under *Unreleased*
- [ ] No program data, supplier material or flight records added
