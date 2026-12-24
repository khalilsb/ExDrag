"""Documentation integrity: relative links and anchors resolve, and figures match the code."""
import json
import re
import tempfile
import unittest
from pathlib import Path

from examples.figures import FIGURES, build
from exdrag import Case, evaluate
from exdrag.studies.plan import load_inventory

ROOT = Path(__file__).resolve().parents[1]
SKIP = {".venv", "results", "dist", "build", ".git", "node_modules"}
LINK = re.compile(r"\]\(([^)\s]+)\)")
FENCE = re.compile(r"^(```|~~~)")


def markdown_files():
    for path in sorted(ROOT.rglob("*.md")):
        parts = set(path.relative_to(ROOT).parts)
        if not parts & SKIP and not any(p.endswith(".egg-info") for p in parts):
            yield path


def prose(path):
    """Lines outside fenced code blocks."""
    inside = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if FENCE.match(line.strip()):
            inside = not inside
        elif not inside:
            yield line


def slug(heading):
    """GitHub heading anchor: lowercase, punctuation dropped, spaces to hyphens."""
    text = re.sub(r"[^\w\- ]", "", heading.strip().lower())
    return text.replace(" ", "-")


def anchors(path):
    seen = {}
    found = set()
    for line in prose(path):
        if line.startswith("#"):
            base = slug(line.lstrip("#"))
            count = seen.get(base, 0)
            found.add(base if count == 0 else f"{base}-{count}")
            seen[base] = count + 1
    return found


class Links(unittest.TestCase):
    def test_relative_links_and_anchors_resolve(self):
        broken = []
        for page in markdown_files():
            for line in prose(page):
                for target in LINK.findall(line):
                    if re.match(r"^[a-z][a-z0-9+.-]*:", target):
                        continue
                    file, _, anchor = target.partition("#")
                    dest = (page.parent / file).resolve() if file else page
                    name = page.relative_to(ROOT).as_posix()
                    if not dest.exists():
                        broken.append(f"{name}: {target}")
                    elif anchor and dest.suffix == ".md" and anchor not in anchors(dest):
                        broken.append(f"{name}: {target} (no such heading)")
        self.assertEqual(broken, [])

    def test_every_doc_page_is_indexed(self):
        index = (ROOT / "docs" / "README.md").read_text(encoding="utf-8")
        pages = [p.relative_to(ROOT / "docs").as_posix() for p in (ROOT / "docs").rglob("*.md")
                 if p.name != "README.md"]
        self.assertEqual([p for p in pages if f"({p})" not in index], [])


def portable(node):
    """A JSON schema without the entries that only some supported Pydantic versions write."""
    if isinstance(node, list):
        return [portable(item) for item in node]
    if not isinstance(node, dict):
        return node
    out = {}
    for key, value in node.items():
        if key == "minLength" or (key == "additionalProperties" and value is True) or (key == "enum" and "const" in node):
            continue
        value = portable(value)
        if key != "propertyNames" or value:
            out[key] = value
    return out


class CaseSchema(unittest.TestCase):
    def test_committed_schema_matches_the_case_model(self):
        committed = json.loads((ROOT / "docs" / "case.schema.json").read_text(encoding="utf-8"))
        self.assertEqual(portable(committed), portable(Case.model_json_schema()),
                         "docs/case.schema.json is stale: regenerate it as CONTRIBUTING.md describes")


class ReviewRecord(unittest.TestCase):
    def test_filled_record_matches_the_cases_it_names(self):
        page = (ROOT / "docs" / "examples" / "review-record.md").read_text(encoding="utf-8").replace("\u2212", "-")
        plan = load_inventory(ROOT / "cases" / "atr42_inventory.yaml")
        before, after = (evaluate(plan.build("cruise", name)) for name in ("nominal", "low"))
        old, new = before["evaluated_subtotal"], after["evaluated_subtotal"]
        for value in (f'{old["counts"]:.6f}', f'{new["counts"]:.6f}', f'{new["counts"] - old["counts"]:.6f}',
                      f'{new["force_N"] - old["force_N"]:.5f}', f'{len(before["unresolved"])} rows are unresolved'):
            self.assertIn(value, page)
        rows = {r["effect"]: r for r in after["rows"]}
        changes = {r["effect"]: rows[r["effect"]]["counts"] - r["counts"] for r in before["rows"]
                   if r["counts"] is not None and rows[r["effect"]]["counts"] != r["counts"]}
        # One table line per group: its keys, and their summed change.
        listed = []
        for line in page.splitlines():
            keys = re.findall(r"`([a-z_A-Z]+\.[a-z_]+)`", line.split("|")[1]) if line.startswith("| `") else []
            if keys:
                listed += keys
                self.assertIn(f'| {sum(changes[k] for k in keys):.6f} |', line)
        self.assertEqual(sorted(listed), sorted(changes))
        # The limitation it states: without the cowl finish rows, which critical onset zeroes.
        cowl = sum(changes[k] for k in ("cowl_L.finish", "cowl_R.finish"))
        self.assertIn(f'{sum(changes.values()) - cowl:.6f} counts', page)
        for result in (before, after):
            self.assertTrue(all(r["critical_onset_force_N"] == 0 for r in result["rows"]
                                if r["effect"] in ("cowl_L.finish", "cowl_R.finish")))


class Figures(unittest.TestCase):
    def test_committed_figures_match_a_fresh_build(self):
        committed = ROOT / "docs" / "figures"
        with tempfile.TemporaryDirectory() as tmp:
            build(Path(tmp))
            for name in FIGURES:
                fresh = (Path(tmp) / name).read_bytes()
                self.assertEqual((committed / name).read_bytes(), fresh,
                                 f"{name} is stale. Run python -m examples.figures and review it.")
        self.assertEqual(sorted(p.name for p in committed.glob("*.svg")), sorted(FIGURES))

    def test_every_figure_is_used(self):
        text = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "docs").rglob("*.md"))
        self.assertEqual([n for n in FIGURES if f"figures/{n}" not in text], [])


if __name__ == "__main__":
    unittest.main()
