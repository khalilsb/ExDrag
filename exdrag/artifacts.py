"""Shared writers and integrity checks for every saved bundle: runs, comparisons and studies."""
import csv

from .provenance import digest, serialize

FORMULA_PREFIXES = ("=", "+", "-", "@")


def write_csv(path, rows):
    """UTF-8 CSV with a BOM for spreadsheets. Quote text a spreadsheet could run as a formula."""
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        for row in rows:
            writer.writerow({k: "'" + v if isinstance(v, str) and v.startswith(FORMULA_PREFIXES)
                             else v for k, v in row.items()})


def write_manifest(path, folder, names):
    """Record SHA-256 hashes of the named files in folder. Write the manifest last."""
    path.write_bytes(serialize({name: digest((folder / name).read_bytes()) for name in names}))


def check_manifest(folder, hashes, names, label=""):
    """Require exactly the named files and matching hashes. Label names the bundle in errors."""
    names = list(names)
    if not isinstance(hashes, dict) or set(hashes) != set(names):
        raise ValueError(f"Unexpected or incomplete {label + ' ' if label else ''}manifest")
    for name in names:
        if digest((folder / name).read_bytes()) != hashes[name]:
            prefix = f"{label.capitalize()} checksum" if label else "Checksum"
            raise ValueError(f"{prefix} mismatch for {name}")
    return hashes
