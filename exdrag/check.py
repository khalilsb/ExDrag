"""Find input errors before a run, one plain line each, named by feature. Writes nothing."""
import yaml
from pydantic import ValidationError

from .accounting import evaluate
from .io import load_data
from .methods import Unsupported, calculate
from .schema import Case

ERRORS = (OSError, ValueError, KeyError, ArithmeticError, yaml.YAMLError)


def _locate(data, loc):
    """Name the row a validation error sits in by its ids, then the field inside it."""
    owner, field, node = [], [], data
    for part in loc:
        # Pydantic puts the geometry type into the path. It is not a field of the input.
        if isinstance(node, dict) and field[-1:] == ["geometry"] and part not in node and part == node.get("type"):
            continue
        try:
            node = node[part]
        except (KeyError, IndexError, TypeError):
            node = None
        name = node.get("id") if isinstance(part, int) and isinstance(node, dict) else None
        if isinstance(name, str):
            # field ends with the list's own name, such as features or components.
            owner += [*(p for p in field[:-1] if p != "assemblies"), name]
            field = []
        else:
            field.append(str(part))
    return [".".join(path) for path in (owner, field) if path]


def message(error):
    """What one validation error says, with the value refused where it is a single one."""
    text = error["msg"].removeprefix("Value error, ")
    if error["type"] != "value_error" and isinstance(error.get("input"), (str, int, float)):
        text += f", got {error['input']!r}"
    return text


def problems(exc, data=None):
    """Plain lines for a failure to load or validate. data is the input the failing model was built from."""
    if isinstance(exc, ValidationError):
        for error in exc.errors():
            where = _locate(data, error["loc"])
            for line in message(error).split("\n"):
                yield ": ".join([*where, line])
    elif isinstance(exc, yaml.MarkedYAMLError) and exc.problem_mark:
        yield f"Line {exc.problem_mark.line + 1}: {exc.problem}"
    else:
        yield from str(exc).split("\n")


def check_features(case):
    """Errors and open items of a valid case: each feature on its own, so one failure does not hide the next."""
    errors = []
    for f in case.inventory():
        if f.action in ("included", "unresolved"):
            continue
        try:
            calculate(case, f)
        except Unsupported:
            pass
        except (ValueError, ArithmeticError, KeyError) as exc:
            errors.append(f"{f.id}: {exc}")
    if errors:
        return errors, []
    try:
        result = evaluate(case)
    except ERRORS as exc:
        return list(problems(exc)), []
    open_items = [f"{r['id']}: {r['note']}" for r in result["rows"] if r["id"] in result["unresolved"]]
    return [], open_items + [f"Missing expected effect {key}" for key in result["missing_effects"]]


def check_case(path):
    """(errors, open items, feature rows) of a case file."""
    data = None
    try:
        data = load_data(path)
        case = Case.model_validate(data)
    except ERRORS as exc:
        return list(problems(exc, data)), [], 0
    return *check_features(case), len(case.inventory())


def report(path, errors, open_items, rows):
    """Print a check's findings. Returns its exit code: 1 for errors, never the strict code 2."""
    if errors:
        for line in errors:
            print(line)
        print(f"{len(errors)} error{'s' if len(errors) != 1 else ''} in {path}")
        return 1
    for line in open_items:
        print(f"Open - {line}")
    print(f"No errors in {path}: {rows} feature rows, {len(open_items)} open")
    return 0
