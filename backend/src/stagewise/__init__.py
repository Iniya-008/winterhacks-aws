"""StageWise: the model reads, code decides."""

from importlib import resources as _resources
import json as _json

__version__ = "1.0.0"


def resource_text(*parts: str) -> str:
    return _resources.files(__package__).joinpath("resources", *parts).read_text(encoding="utf-8")


def resource_json(*parts: str):
    return _json.loads(resource_text(*parts))
