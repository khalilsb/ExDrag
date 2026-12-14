"""Load unambiguous input and save verifiable result bundles."""
import csv
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

import yaml

from .accounting import evaluate
from .empirical import catalog
from .provenance import digest, serialize
from .report import render
from .schema import Case

ARTIFACTS = ("case.snapshot.json", "catalog.json", "report.json", "summary.html", "ledger.csv")


class UniqueLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if not isinstance(key, str) or key in seen:
                raise ValueError(f"Invalid or duplicate key {key!r} at line {key_node.start_mark.line+1}")
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def _unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate JSON field")
    return dict(pairs)


def load_data(path):
    """Read a case or study with the same duplicate-key checks."""
    path = Path(path)
    raw = path.read_text(encoding="utf-8-sig")
    if path.suffix.lower() == ".json":
        return json.loads(raw, object_pairs_hook=_unique)
    return yaml.load(raw, Loader=UniqueLoader)


def load_case(path):
    return Case.model_validate(load_data(path))


def _write_bundle(model, result, folder):
    (folder / "case.snapshot.json").write_bytes(serialize(model.model_dump(mode="json")))
    (folder / "catalog.json").write_bytes(serialize(catalog()))
    (folder / "report.json").write_bytes(serialize(result))
    (folder / "summary.html").write_bytes(render(result).encode())
    with (folder / "ledger.csv").open("w", newline="", encoding="utf-8-sig") as out:
        writer = csv.DictWriter(out, fieldnames=result["rows"][0].keys())
        writer.writeheader()
        for row in result["rows"]:
            writer.writerow({key: "'" + val if isinstance(val, str) and val.startswith(("=", "+", "-", "@"))
                             else val for key, val in row.items()})
    hashes = {name: digest((folder / name).read_bytes()) for name in ARTIFACTS}
    (folder / "manifest.json").write_bytes(serialize(hashes))


def verify_results(directory):
    """Verify file integrity and the report's references without running new calculations."""
    folder = Path(directory)
    hashes = json.loads((folder / "manifest.json").read_bytes(), object_pairs_hook=_unique)
    if not isinstance(hashes, dict) or set(hashes) != set(ARTIFACTS):
        raise ValueError("Unexpected or incomplete manifest")
    for name in ARTIFACTS:
        if digest((folder / name).read_bytes()) != hashes[name]:
            raise ValueError(f"Checksum mismatch for {name}")
    report = json.loads((folder / "report.json").read_bytes(), object_pairs_hook=_unique)
    if (report["input_sha256"] != hashes["case.snapshot.json"]
            or report["catalog_sha256"] != hashes["catalog.json"]):
        raise ValueError("Report refers to a different input or catalog")
    return report


def write_results(model, result, directory, *, archive=False):
    """Recompute before saving to reject stale inputs or edited results."""
    model = Case.model_validate(model.model_dump() if isinstance(model, Case) else model)
    fresh = evaluate(model)
    if fresh != result:
        raise ValueError("Results do not match this case and model version. Re-evaluate before saving.")
    folder = Path(directory)
    folder.parent.mkdir(exist_ok=True, parents=True)
    with TemporaryDirectory(dir=folder.parent) as temp:
        staged = Path(temp) / "bundle"
        staged.mkdir()
        _write_bundle(model, fresh, staged)
        verify_results(staged)
        if archive:
            # Reserve this path atomically. Never republish a previous archive.
            folder.mkdir()
        else:
            folder.mkdir(exist_ok=True)
        # Keep other user files. An interrupted update is detectable by a missing manifest.
        lock = folder / ".exdrag-writing"
        lock.touch(exist_ok=False)
        try:
            (folder / "manifest.json").unlink(missing_ok=True)
            for name in (*ARTIFACTS, "manifest.json"):
                os.replace(staged / name, folder / name)
        finally:
            lock.unlink(missing_ok=True)
