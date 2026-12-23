"""Package layering, method registration and program neutrality. See docs/development/architecture.md."""
import ast
from pathlib import Path
from typing import get_args
import unittest

import exdrag
from exdrag.matching import DATUM, require_matched
from exdrag.methods import LOCAL
from exdrag.schema import Cooling, Geometry, Installed, Strip, Unmodeled
from exdrag.studies.plan import load_inventory

PACKAGE = Path(exdrag.__file__).parent
PLAN = Path(__file__).resolve().parents[1] / "cases" / "atr42_inventory.yaml"

# A module may import from its own layer or a lower one at import time.
LAYERS = (
    {"records", "version", "boundary_layer", "roughness", "profiles", "empirical"},
    {"conditions", "schema", "provenance"},
    {"methods", "accounting", "matching"},
    {"svg", "tables", "artifacts", "report", "io", "comparison", "check"},
    {"studies"},
    {"cli", "study", "__init__", "__main__"},
)
LEVEL = {name: level for level, names in enumerate(LAYERS) for name in names}


def parts(path):
    return path.relative_to(PACKAGE).with_suffix("").parts


def imports(path):
    """First package component of each import that runs when the module loads."""
    here = parts(path)
    for node in ast.parse(path.read_text(encoding="utf-8")).body:
        if isinstance(node, ast.ImportFrom) and node.level:
            base = here[:len(here) - node.level]
            for target in ([node.module] if node.module else [a.name for a in node.names]):
                yield (*base, *target.split("."))[0]


class Layout(unittest.TestCase):
    def test_imports_point_down(self):
        for path in sorted(PACKAGE.rglob("*.py")):
            owner = parts(path)[0]
            self.assertIn(owner, LEVEL, f"Assign {owner} to a layer")
            for target in imports(path):
                with self.subTest(module="/".join(parts(path)), imports=target):
                    self.assertLessEqual(LEVEL[target], LEVEL[owner])

    def test_every_geometry_has_one_route(self):
        union, _ = get_args(Geometry)
        types = {g: get_args(g.model_fields["type"].annotation)[0] for g in get_args(union)}
        special = {types[g] for g in (Cooling, Installed, Strip, Unmodeled)}
        self.assertEqual(set(LOCAL) | special, set(types.values()))
        self.assertFalse(set(LOCAL) & special)

    def test_library_names_no_aircraft_program(self):
        for path in sorted(PACKAGE.rglob("*.py")):
            with self.subTest(module="/".join(parts(path))):
                self.assertNotRegex(path.read_text(encoding="utf-8"), r"\bATR\b|\batr42")

    def test_released_sweep_import(self):
        from exdrag.studies import sweep
        from exdrag.study import sweep as released
        self.assertIs(released, sweep.sweep)


class Matching(unittest.TestCase):
    def setUp(self):
        plan = load_inventory(PLAN)
        self.a = plan.build("cruise", "nominal")
        self.b = plan.build("cruise", "low")

    def test_case_identity_and_geometry_may_differ(self):
        require_matched(self.a, self.b, ("operating_point", "flow_reference"))

    def test_each_difference_is_named(self):
        for part, field, value, message in (
            ("baseline", "S_ref_m2", 60.0, "baseline S_ref_m2"),
            ("baseline", "id", "other", "baseline id"),
            ("case", "V_inf_m_s", 1.0, "freestream or local flow: V_inf_m_s"),
            ("study", "flow_reference", "other", "study flow_reference"),
        ):
            with self.subTest(field=field):
                other = self.b.model_copy(deep=True)
                setattr(getattr(other, part), field, value)
                with self.assertRaisesRegex(ValueError, message):
                    require_matched(self.a, other, ("operating_point", "flow_reference"))

    def test_narrower_rules_are_explicit(self):
        self.b.baseline.id = "other"
        next(iter(self.b.case.local_flow.values())).q_edge_Pa *= 1.1
        with self.assertRaisesRegex(ValueError, "local_flow"):
            require_matched(self.a, self.b, (), baseline=DATUM)
        require_matched(self.a, self.b, (), baseline=DATUM, flow=False)
        self.b.study = None
        with self.assertRaisesRegex(ValueError, "study record"):
            require_matched(self.a, self.b, ())


if __name__ == "__main__":
    unittest.main()
