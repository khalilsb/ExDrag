# Drag review record

[Docs](../README.md) · [Program workflow](program-workflow.md)

A template. Copy it into the controlled study folder, outside this repository. Replace the prompts with evidence and use one record per decision. Record the applicable configuration and the remaining limitations even when the estimate is accepted. See a [filled record](../examples/review-record.md).

| Field | Entry |
|---|---|
| Decision, intended use and acceptance criterion | |
| Study ID, author, reviewer and date | |
| Aircraft, geometry revision, serial range or modification applicability | |
| Survey ID, inspection date, drawing and measurement references | |
| Baseline CFD, test or polar revision and force surface set | |
| Reference area, axes, symmetry, trim and lift matching | |
| Operating points, power, thermal demand, configuration and atmosphere | |
| Transition, finish, contamination and local-flow evidence | |
| ExDrag version, source revision or wheel hash, Python and dependencies | |
| Run path, manifest hash, catalog version and input hash | |
| Previous accepted run, change reason and rollback location | |

## Scope reconciliation

| Physical effect key | Old owner and method | New owner and method | Evidence or reason | Difference in counts | Open issue and responsible person |
|---|---|---|---|---:|---|
| | | | | | |

Record all missing or unresolved effects and their treatment. List changes in any allowance. Identify transfers to CFD, propulsion, thermal or flight-performance models.

## Matched comparison

| Point and configuration | Baseline counts | Supplied | Screening | Other owned terms | Reconstructed counts | Uncertainty or range |
|---|---:|---:|---:|---:|---:|---|
| A · released | | | | | | |
| A · recalculated with current method | | | | | | |
| B · proposed with current method | | | | | | |

Use a common reference and enter each increment once. The ExDrag subtotal already includes supplied and screening columns. Mark incomplete results and list external terms. Document why any unmatched conditions can be compared.

## Evidence and disposition

- Record replay result, integrity check and any difference from the previous release.
- Identify validation data, holdout cases, model domain, residuals and metrology uncertainty.
- State applicable flight conditions and remaining limitations. Identify the downstream polar, installation deck or mission version receiving the change.
- Record disposition, reviewer, date and evidence location. Identify what would trigger a repeat review, such as a new seal design, mesh revision, repair, coating or power schedule.
