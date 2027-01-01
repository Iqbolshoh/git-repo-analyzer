"""Byte-size parsing and formatting (binary units)."""

from __future__ import annotations

import re

_SIZE = re.compile(r"^\s*(\d+(?:\.\d+)?)\s*([kmgt]?)(?:i?b)?\s*$", re.IGNORECASE)
_UNITS = {"": 1, "k": 1024, "m": 1024**2, "g": 1024**3, "t": 1024**4}


def parse_size(text: str) -> int:
    """Parse sizes like ``500K``, ``5M``, ``1.5MiB``, ``2GB`` or ``1048576`` (bytes).

    Units are binary (K = 1024 bytes). Raises ValueError for invalid input.
    """
    match = _SIZE.match(text)
    if not match:
        raise ValueError(f"invalid size: {text!r} (examples: 500K, 5M, 1.5MiB, 1048576)")
    value = float(match.group(1)) * _UNITS[match.group(2).lower()]
    if value < 1:
        raise ValueError(f"size must be at least 1 byte: {text!r}")
    return int(value)


def human_size(num_bytes: int) -> str:
    """Format a byte count: ``512 B``, ``1.5 KiB``, ``5.0 MiB``."""
    size = float(num_bytes)
    for unit in ("B", "KiB", "MiB", "GiB"):
        if size < 1024 or unit == "GiB":
            return f"{int(size)} {unit}" if unit == "B" else f"{size:.1f} {unit}"
        size /= 1024
    return f"{num_bytes} B"  # pragma: no cover
