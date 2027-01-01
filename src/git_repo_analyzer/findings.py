"""Finding model shared by all analyzers."""

from __future__ import annotations

from dataclasses import asdict, dataclass

# Severity levels, lowest first. There is intentionally no numeric health score:
# each finding explains itself and the summary only counts findings per level.
INFO = "info"
WARNING = "warning"
SEVERITIES = (INFO, WARNING)


def severity_rank(severity: str) -> int:
    return SEVERITIES.index(severity)


@dataclass
class Finding:
    """One observation worth showing to the user.

    ``code`` is a stable identifier (e.g. ``large-file``), ``message`` says what
    was found, ``reason`` why it matters and ``recommendation`` what to do.
    """

    code: str
    severity: str
    section: str
    message: str
    reason: str
    recommendation: str

    def __post_init__(self) -> None:
        if self.severity not in SEVERITIES:
            raise ValueError(f"unknown severity: {self.severity}")

    def to_dict(self) -> dict[str, str]:
        return asdict(self)
