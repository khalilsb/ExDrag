"""Find every error in an inventory plan before a study runs: all phases and scenarios, nothing written."""
from ..check import ERRORS, check_features, problems
from ..io import load_data
from .inventory import summarize
from .plan import Inventory


def check_plan(path):
    """(errors, open items, feature rows) of an inventory plan file."""
    try:
        data = load_data(path)
    except ERRORS as exc:
        return list(problems(exc)), [], 0
    return check_data(data)


def check_data(data):
    """The same for a plan already loaded."""
    try:
        plan = Inventory.model_validate(data)
    except ERRORS as exc:
        return list(problems(exc, data)), [], 0
    varied = {key for t in plan.tolerances.values() if t.priced for key in t.effects}
    errors, open_items, rows = {}, {}, 0
    cases = [(phase, scenario) for phase in plan.points for scenario in plan.scenarios]
    for phase, scenario in cases:
        try:
            case = plan.build(phase, scenario)
        except ERRORS as exc:
            found, unresolved = getattr(exc, "lines", None) or list(problems(exc)), []
        else:
            rows = len(case.inventory())
            found, unresolved = check_features(case)
            if not found:
                # A study refuses a limit on a feature it cannot price.
                varied_ids = {f.id for f in case.inventory() if f.effect in varied and f.action == "add"}
                found = [f"Unpriced tolerance target {item}" for item in unresolved
                         if item.split(": ", 1)[0] in varied_ids]
        for store, lines in ((errors, found), (open_items, unresolved)):
            for line in lines:
                store.setdefault(line, []).append(f"{phase}.{scenario}")
    if not errors:
        # The inventory study's own rules, last. The isolated limits a ranking adds are not checked.
        try:
            list(summarize(plan))
        except ERRORS as exc:
            errors = {line: [] for line in problems(exc)}

    def label(found):
        return [f"{line}  [{seen[0]}{f' and {len(seen) - 1} more' if len(seen) > 1 else ''}]"
                if seen and len(seen) < len(cases) else line for line, seen in found.items()]

    return label(errors), label(open_items), rows
