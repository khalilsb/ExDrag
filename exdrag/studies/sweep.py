"""One-at-a-time dimension sweeps. Keep geometry and flow statuses in each sample."""
from ..accounting import evaluate
from ..schema import Case


def sweep(model: Case, feature_id: str, dimension: str, values):
    data = model.model_dump()
    for component in data["components"]:
        for feature in component["features"]:
            if f'{component["id"]}.{feature["id"]}' == feature_id:
                row = feature
                break
        else:
            continue
        break
    else:
        row = next((item for item in data["features"] if item["id"] == feature_id), None)
    if row is None or dimension not in row["geometry"]:
        raise ValueError("Unknown feature ID or dimension")
    if not isinstance(row["geometry"][dimension], float):
        raise ValueError("Select a real-valued scalar geometry field")
    results = []
    for value in values:
        row["geometry"][dimension] = value
        report = evaluate(data)
        target = next(r for r in report["rows"] if r["id"] == feature_id)
        results.append({"feature": feature_id, "dimension": dimension, "value": value,
                        "status": target["status"], "feature_counts": target["counts"],
                        "feature_force_N": target["force_N"], "note": target["note"]})
    return results
