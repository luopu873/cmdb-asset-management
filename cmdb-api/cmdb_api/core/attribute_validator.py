"""CI attribute runtime validator.

Validates a CI's ``attributes`` dict against its ``CIType.attribute_schema``.
Supports string, int, float, bool, enum, list, ip, and cidr types.

Data Director: 实现 attribute_schema 深度校验 (TODO 消除)
"""

from __future__ import annotations

import ipaddress
import re
from typing import Any

from cmdb_api.core.exceptions import ValidationError


# ---------------------------------------------------------------------------
# Built-in type validators
# ---------------------------------------------------------------------------

def _validate_string(value: Any, meta: dict[str, Any], attr_name: str) -> None:
    if not isinstance(value, str):
        raise ValidationError(f"Attribute '{attr_name}' must be a string, got {type(value).__name__}")
    if "min_length" in meta and len(value) < meta["min_length"]:
        raise ValidationError(
            f"Attribute '{attr_name}' length must be >= {meta['min_length']}, got {len(value)}"
        )
    if "max_length" in meta and len(value) > meta["max_length"]:
        raise ValidationError(
            f"Attribute '{attr_name}' length must be <= {meta['max_length']}, got {len(value)}"
        )
    if "pattern" in meta and not re.match(meta["pattern"], value):
        raise ValidationError(
            f"Attribute '{attr_name}' does not match pattern {meta['pattern']!r}"
        )


def _validate_int(value: Any, meta: dict[str, Any], attr_name: str) -> None:
    if not isinstance(value, int) or isinstance(value, bool):
        raise ValidationError(f"Attribute '{attr_name}' must be an integer")
    if "min" in meta and value < meta["min"]:
        raise ValidationError(f"Attribute '{attr_name}' must be >= {meta['min']}")
    if "max" in meta and value > meta["max"]:
        raise ValidationError(f"Attribute '{attr_name}' must be <= {meta['max']}")


def _validate_float(value: Any, meta: dict[str, Any], attr_name: str) -> None:
    if not isinstance(value, (int, float)) or isinstance(value, bool):
        raise ValidationError(f"Attribute '{attr_name}' must be a number")
    if "min" in meta and value < meta["min"]:
        raise ValidationError(f"Attribute '{attr_name}' must be >= {meta['min']}")
    if "max" in meta and value > meta["max"]:
        raise ValidationError(f"Attribute '{attr_name}' must be <= {meta['max']}")


def _validate_bool(value: Any, _meta: dict[str, Any], attr_name: str) -> None:
    if not isinstance(value, bool):
        raise ValidationError(f"Attribute '{attr_name}' must be a boolean")


def _validate_enum(value: Any, meta: dict[str, Any], attr_name: str) -> None:
    choices = meta.get("choices", [])
    if value not in choices:
        raise ValidationError(
            f"Attribute '{attr_name}' must be one of {choices!r}, got {value!r}"
        )


def _validate_list(value: Any, meta: dict[str, Any], attr_name: str) -> None:
    if not isinstance(value, list):
        raise ValidationError(f"Attribute '{attr_name}' must be a list")
    if "min_items" in meta and len(value) < meta["min_items"]:
        raise ValidationError(
            f"Attribute '{attr_name}' must have at least {meta['min_items']} items"
        )
    if "max_items" in meta and len(value) > meta["max_items"]:
        raise ValidationError(
            f"Attribute '{attr_name}' must have at most {meta['max_items']} items"
        )
    item_type = meta.get("item_type")
    if item_type:
        for idx, item in enumerate(value):
            _dispatch(item, {"type": item_type}, f"{attr_name}[{idx}]")


def _validate_ip(value: Any, _meta: dict[str, Any], attr_name: str) -> None:
    if not isinstance(value, str):
        raise ValidationError(f"Attribute '{attr_name}' must be an IP string")
    try:
        ipaddress.ip_address(value)
    except ValueError as exc:
        raise ValidationError(f"Attribute '{attr_name}' is not a valid IP address: {exc}")


def _validate_cidr(value: Any, _meta: dict[str, Any], attr_name: str) -> None:
    if not isinstance(value, str):
        raise ValidationError(f"Attribute '{attr_name}' must be a CIDR string")
    try:
        ipaddress.ip_network(value, strict=False)
    except ValueError as exc:
        raise ValidationError(f"Attribute '{attr_name}' is not a valid CIDR: {exc}")


# ---------------------------------------------------------------------------
# Dispatcher
# ---------------------------------------------------------------------------

_TYPE_HANDLERS: dict[str, Any] = {
    "string": _validate_string,
    "int": _validate_int,
    "float": _validate_float,
    "bool": _validate_bool,
    "enum": _validate_enum,
    "list": _validate_list,
    "ip": _validate_ip,
    "cidr": _validate_cidr,
}


def _dispatch(value: Any, meta: dict[str, Any], attr_name: str) -> None:
    attr_type = meta.get("type")
    if attr_type is None:
        raise ValidationError(f"Attribute '{attr_name}' schema missing 'type' field")
    handler = _TYPE_HANDLERS.get(attr_type)
    if handler is None:
        raise ValidationError(
            f"Attribute '{attr_name}' uses unknown type '{attr_type}'. "
            f"Supported: {list(_TYPE_HANDLERS.keys())}"
        )
    handler(value, meta, attr_name)


# ---------------------------------------------------------------------------
# Public API
# ---------------------------------------------------------------------------

def validate_attributes(
    attributes: dict[str, Any],
    attribute_schema: dict[str, Any],
    *,
    allow_unknown: bool = False,
) -> None:
    """Validate CI attributes against a CIType schema.

    Args:
        attributes: The attribute values to validate.
        attribute_schema: The ``CIType.attribute_schema`` definition.
        allow_unknown: If False (default), raises on attributes not defined
            in the schema. If True, extra attributes are silently accepted.

    Raises:
        ValidationError: If any attribute fails schema validation.
    """
    for attr_name, value in attributes.items():
        meta = attribute_schema.get(attr_name)
        if meta is None:
            if not allow_unknown:
                raise ValidationError(
                    f"Unknown attribute '{attr_name}' not defined in CI type schema. "
                    f"Allowed: {list(attribute_schema.keys())}"
                )
            continue
        if not isinstance(meta, dict):
            raise ValidationError(
                f"Schema for attribute '{attr_name}' must be a dict, got {type(meta).__name__}"
            )
        _dispatch(value, meta, attr_name)

    # Check required attributes
    for attr_name, meta in attribute_schema.items():
        if meta.get("required") and attr_name not in attributes:
            raise ValidationError(f"Required attribute '{attr_name}' is missing")
