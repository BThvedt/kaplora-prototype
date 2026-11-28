from importlib import import_module

_MODULES = {"breast": "kaplora.diseases.breast"}


def get(disease: str):
    try:
        return import_module(_MODULES[disease])
    except KeyError:
        raise ValueError(f"no disease module for {disease!r}")