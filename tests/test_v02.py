import math
import unittest
from pathlib import Path

from exdrag import evaluate, load_case
from exdrag.boundary_layer import flat_plate
from exdrag.empirical import catalog
from exdrag.roughness import equivalent_sand_grain, rough_wall
from exdrag.study import sweep


EXAMPLE = Path(__file__).resolve().parents[1] / "cases" / "aircraft_inventory.yaml"


class V02Checks(unittest.TestCase):
    def test_blasius(self):
        plate = flat_plate(1, 20, 1, 2e-5, "laminar")
        self.assertAlmostEqual(plate.delta99_m, .00491)
        self.assertAlmostEqual(plate.delta_star_m, .0017208)
        self.assertAlmostEqual(plate.theta_m, .000664)
        self.assertAlmostEqual(plate.tau_wall_Pa, .1328)

    def test_turbulent_integral(self):
        p = flat_plate(1, 20, 1, 2e-5, "turbulent")
        p_next = flat_plate(1.00001, 20, 1, 2e-5, "turbulent")
        self.assertAlmostEqual((p_next.theta_m-p.theta_m)/.00001, p.cf/2)
        self.assertAlmostEqual(p.delta99_m/p.power_law_edge_m, .99**7)
        self.assertAlmostEqual(p.delta_star_m/p.theta_m, 9/7)

    def test_measured_and_estimated_ks(self):
        self.assertEqual(equivalent_sand_grain(measured_m=0), 0)
        self.assertAlmostEqual(equivalent_sand_grain(rms_m=1e-5, skewness=0), 4.43e-5)
        with self.assertRaises(ValueError):
            equivalent_sand_grain(rms_m=1e-5, skewness=-1)

    def test_wall_shift_and_limits(self):
        results = [rough_wall(.003, 100, 1.8e-5, ks, .025) for ks in (0, 2e-5, 1e-4, 4e-4)]
        self.assertEqual(results[0].cf, .003)
        self.assertTrue(all(a.cf < b.cf for a,b in zip(results,results[1:])))
        for r in results:
            self.assertAlmostEqual(math.sqrt(2/r.cf)+r.delta_u_plus, math.sqrt(2/.003))
        with self.assertRaises(ValueError):
            rough_wall(.003, 100, 1.8e-5, .002, .025)

    def test_components(self):
        m = load_case(EXAMPLE)
        result = evaluate(m)
        self.assertEqual(len(result["rows"]), 8)
        self.assertEqual(result["unresolved"], ["door_L.seal", "elevator_L.hinge"])
        self.assertAlmostEqual(result["boundary_layers"]["wing"]["re_x"], 110.0/1.8e-5)
        self.assertGreater(sweep(m, "door_L.aft_edge", "signed_height_m", [-.0006])[0]["feature_counts"],
                           result["rows"][0]["counts"])
        data = m.model_dump()
        data["components"][-1]["features"][0].update(action="add", owner="exdrag")
        with self.assertRaisesRegex(ValueError, "baseline effect"):
            evaluate(data)

    def test_cavity_curve_and_basis(self):
        m = load_case(EXAMPLE).model_dump()
        m["components"] = []
        m["features"] = [{
            "id":"demo", "action":"add", "effect":"cavity", "owner":"exdrag",
            "station":"coupon", "geometry":{
                "type":"cavity_curve","diameter_m":.04,"depth_m":.02,
                "diameter_over_delta":2, "depth_over_diameter":[.25,.75],
                "cd_edge":[.02,.04], "source":"Synthetic values", "matched_conditions":True,
            },
        }]
        m["case"]["local_flow"]["coupon"] = {
            "q_edge_Pa":5000, "state":"attached_turbulent", "thickness_m":.02,
            "thickness_definition":"delta99",
        }
        r = evaluate(m)["rows"][0]
        self.assertAlmostEqual(r["force_N"], 5000*math.pi*.04**2/4*.03)
        m["features"][0]["geometry"]["depth_m"] = .05
        self.assertIsNone(evaluate(m)["rows"][0]["force_N"])

    def test_benchmark_catalog_has_all_families(self):
        c = catalog()
        self.assertEqual(set(x["family"] for x in c["benchmarks"].values()),
                         {"step","gap","cavity","fastener"})
        self.assertEqual(c["models"]["tn695_aft_lap"]["cd"], .20)
