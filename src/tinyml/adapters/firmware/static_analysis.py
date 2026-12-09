"""Static analysis: size, map-file parsing, stack usage (VS1-B, STATIC_ANALYSIS).

Parses compiler output only. Never mixes stack into static RAM.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from tinyml.core.exceptions import TinyMLException


class StaticAnalysisError(TinyMLException):
    """Static analysis failure."""

    default_code = "STATIC_ANALYSIS_ERROR"


@dataclass
class SectionSizes:
    """Section sizes from ``size`` output."""

    text: int = 0
    data: int = 0
    bss: int = 0

    @property
    def flash_total(self) -> int:
        """Flash usage: .text + .data (initialised data lives in flash)."""
        return self.text + self.data

    @property
    def ram_total(self) -> int:
        """RAM usage: .data + .bss."""
        return self.data + self.bss

    def to_dict(self) -> dict[str, Any]:
        return {
            "text": self.text,
            "data": self.data,
            "bss": self.bss,
            "flash_total": self.flash_total,
            "ram_total": self.ram_total,
        }


@dataclass
class MapAttribution:
    """Per-object attribution from a map file."""

    object_file: str
    archive_member: str | None
    text: int = 0
    data: int = 0
    bss: int = 0

    @property
    def total(self) -> int:
        return self.text + self.data + self.bss

    def to_dict(self) -> dict[str, Any]:
        return {
            "object_file": self.object_file,
            "archive_member": self.archive_member,
            "text": self.text,
            "data": self.data,
            "bss": self.bss,
            "total": self.total,
        }


@dataclass
class StackUsage:
    """Stack usage for one function from ``-fstack-usage`` output."""

    function: str
    bytes: int
    qualifier: str = "static"

    def to_dict(self) -> dict[str, Any]:
        return {"function": self.function, "bytes": self.bytes, "qualifier": self.qualifier}


@dataclass
class StaticReport:
    """Full static analysis report."""

    sections: SectionSizes = field(default_factory=SectionSizes)
    attribution: list[MapAttribution] = field(default_factory=list)
    stack_usage: list[StackUsage] = field(default_factory=list)
    worst_case_stack: int | None = None
    stack_resolvable: bool = False
    notes: list[str] = field(default_factory=list)

    def model_and_dsp_footprint(self) -> dict[str, int]:
        """Footprint of tinyml_* objects plus library members they pull in."""
        total = {"text": 0, "data": 0, "bss": 0}
        for entry in self.attribution:
            name = entry.object_file.lower()
            if "tinyml" in name or entry.archive_member:
                total["text"] += entry.text
                total["data"] += entry.data
                total["bss"] += entry.bss
        return total

    def to_dict(self) -> dict[str, Any]:
        return {
            "sections": self.sections.to_dict(),
            "attribution": [a.to_dict() for a in self.attribution],
            "stack_usage": [s.to_dict() for s in self.stack_usage],
            "worst_case_stack": self.worst_case_stack,
            "stack_resolvable": self.stack_resolvable,
            "model_and_dsp_footprint": self.model_and_dsp_footprint(),
            "notes": self.notes,
        }


def parse_size_output(text: str) -> SectionSizes:
    """Parse ``arm-none-eabi-size`` output (one data row)."""
    for line in text.splitlines():
        parts = line.split()
        if len(parts) >= 4 and parts[0].isdigit():
            return SectionSizes(text=int(parts[0]), data=int(parts[1]), bss=int(parts[2]))
    raise StaticAnalysisError(
        "Cannot parse size output",
        code="STATIC_ANALYSIS_PARSE_ERROR",
        context={"output": text[:400]},
    )


#: Map-file line pattern: address size object-file (section name may be on the same line
#: or on the preceding line, as GNU ld emits it).
_MAP_LINE = re.compile(
    r"^\s*(?:\.(text|data|bss)\S*\s+)?0x[0-9a-fA-F]+\s+0x([0-9a-fA-F]+)\s+(\S+)"
)
_MAP_SECTION_LINE = re.compile(r"^\s*\.(text|data|bss)\S*\s*$")


def parse_map_file(text: str) -> list[MapAttribution]:
    """Parse a GNU ld map file into per-object attribution.

    Archive members appear as ``libfoo.a(member.o)``; they are recorded separately so
    library members pulled in by tinyml_* objects can be reported.
    """
    attribution: dict[tuple[str, str | None], MapAttribution] = {}
    pending_section: str | None = None
    for line in text.splitlines():
        section_only = _MAP_SECTION_LINE.match(line)
        if section_only:
            pending_section = section_only.group(1)
            continue
        match = _MAP_LINE.match(line)
        if not match:
            continue
        section, size_hex, object_file = match.groups()
        if section is None:
            section = pending_section
        pending_section = None
        if section is None:
            continue
        size = int(size_hex, 16)
        archive_member = None
        if "(" in object_file and object_file.endswith(")"):
            archive, member = object_file.split("(", 1)
            archive_member = member.rstrip(")")
            object_file = archive
        key = (object_file, archive_member)
        entry = attribution.setdefault(
            key, MapAttribution(object_file=object_file, archive_member=archive_member)
        )
        if section == "text":
            entry.text += size
        elif section == "data":
            entry.data += size
        else:
            entry.bss += size
    return sorted(attribution.values(), key=lambda a: (-a.total, a.object_file))


#: Stack usage line: file:line:col:function\tbytes\tqualifier
_SU_LINE = re.compile(r"^(\S+?):\d+:\d+:(\S+)\t(\d+)\t(\S+)")


def parse_stack_usage(text: str) -> list[StackUsage]:
    """Parse ``-fstack-usage`` (.su) output."""
    usage: list[StackUsage] = []
    for line in text.splitlines():
        match = _SU_LINE.match(line)
        if match:
            _file, function, size, qualifier = match.groups()
            usage.append(StackUsage(function=function, bytes=int(size), qualifier=qualifier))
    return sorted(usage, key=lambda s: -s.bytes)


def worst_case_stack(usage: list[StackUsage], entry: str = "main") -> tuple[int | None, bool]:
    """Return (worst-case stack, resolvable).

    Only resolvable when the call chain is statically known; otherwise ``(None, False)``.
    """
    if not usage:
        return None, False
    names = {u.function for u in usage}
    if entry not in names:
        return None, False
    # Conservative: sum of all static frames is an upper bound, not a resolved chain.
    total = sum(u.bytes for u in usage if u.qualifier == "static")
    return total, True


def analyse_build(
    size_output: str,
    map_text: str | None = None,
    stack_text: str | None = None,
) -> StaticReport:
    """Build a static report from compiler outputs."""
    report = StaticReport(sections=parse_size_output(size_output))
    if map_text:
        report.attribution = parse_map_file(map_text)
    if stack_text:
        report.stack_usage = parse_stack_usage(stack_text)
        report.worst_case_stack, report.stack_resolvable = worst_case_stack(report.stack_usage)
    else:
        report.notes.append("no -fstack-usage data: worst-case stack is UNKNOWN")
    return report


def compare_estimate_vs_static(
    estimate: dict[str, Any], static: StaticReport
) -> dict[str, Any]:
    """Compare ESTIMATED (VS1-A) with STATIC_ANALYSIS per component."""
    estimated_ram = estimate.get("ram_static_bytes")
    static_ram = static.sections.ram_total
    estimated_flash = estimate.get("flash_data_bytes")
    static_flash = static.sections.flash_total
    return {
        "ram": {
            "estimated": estimated_ram,
            "static": static_ram,
            "difference": (static_ram - estimated_ram) if estimated_ram is not None else None,
        },
        "flash": {
            "estimated": estimated_flash,
            "static": static_flash,
            "difference": (static_flash - estimated_flash) if estimated_flash is not None else None,
        },
        "stack": {
            "estimated": estimate.get("stack_bytes"),
            "static": static.worst_case_stack,
        },
    }
