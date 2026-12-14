"""Deterministic identity of the validated case and the coefficients used by this build."""
import hashlib
import json

from .empirical import catalog
from .version import __version__


def serialize(data):
    return (json.dumps(data, indent=2, sort_keys=True, allow_nan=False) + "\n").encode()


def digest(data):
    return hashlib.sha256(data).hexdigest()


def identity(model):
    database = catalog()
    return {
        "package_version": __version__,
        "catalog_version": database["version"],
        "catalog_sha256": digest(serialize(database)),
        "input_sha256": digest(serialize(model.model_dump(mode="json"))),
    }
