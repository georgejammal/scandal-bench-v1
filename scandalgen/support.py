"""Shared primitives for the generator and isolated reader."""

import json


class Infeasible(ValueError):
    pass


def guard(condition, message):
    if not condition:
        raise Infeasible(message)


def encode(obj):
    return json.dumps(
        obj, ensure_ascii=False, sort_keys=True, allow_nan=False, separators=(",", ":")
    )
