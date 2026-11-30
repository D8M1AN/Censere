"""Collects extraction notes, review flags and per-field source records."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Notes:
    notes: list[str] = field(default_factory=list)
    review: list[str] = field(default_factory=list)
    sources: list[dict[str, Any]] = field(default_factory=list)

    def add(self, msg: str, review: bool = False) -> None:
        if msg and msg not in self.notes:
            self.notes.append(msg)
        if review and msg not in self.review:
            self.review.append(msg)

    def source(self, field_name: str, value: Any, source_type: str, **kw: Any) -> None:
        """Record where a value came from (source_type: reported / derived / metadata)."""
        rec = {"field": field_name, "value": value, "source_type": source_type}
        rec.update(kw)
        self.sources.append(rec)
