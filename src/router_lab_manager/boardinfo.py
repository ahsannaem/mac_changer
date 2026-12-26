"""Exact, length-preserving MAC edits for an inspected board-info file."""

from dataclasses import dataclass
import re

from .validators import normalize_unicast_mac


@dataclass(frozen=True)
class MacEdit:
    offset: int
    before: bytes
    after: bytes
    original: bytes

    def output(self) -> bytes:
        return self.original[:self.offset] + self.after + self.original[self.offset + len(self.before):]


def preview_mac_edit(data: bytes, old_mac: str, new_mac: str) -> MacEdit:
    old = normalize_unicast_mac(old_mac)
    new = normalize_unicast_mac(new_mac)
    if old == new:
        raise ValueError("New MAC matches the current MAC")
    matches = []
    variants = {old.encode(): new.encode(), old.upper().encode(): new.upper().encode()}
    for before, after in variants.items():
        start = 0
        while (offset := data.find(before, start)) >= 0:
            matches.append((offset, before, after))
            start = offset + 1
    if len(matches) != 1:
        raise ValueError(f"Expected one exact MAC occurrence, found {len(matches)}")
    offset, before, after = matches[0]
    return MacEdit(offset, before, after, data)


_FIELD = re.compile(rb'obj\.id\s*=\s*"(0x[0-9a-fA-F]+)"\s*;\s*obj\.value\s*=\s*"([^"]*)"\s*;')


def mac_fields(data: bytes) -> dict[int, str]:
    """List MAC-valued board-info fields by numeric object ID."""
    result = {}
    for match in _FIELD.finditer(data):
        try:
            value = normalize_unicast_mac(match.group(2).decode("ascii"))
        except (UnicodeDecodeError, ValueError):
            continue
        field_id = int(match.group(1), 16)
        if field_id in result:
            raise ValueError(f"Duplicate board-info field 0x{field_id:x}")
        result[field_id] = value
    return result


def preview_field_edit(data: bytes, field_id: int, new_mac: str) -> MacEdit:
    """Edit exactly one selected MAC field, preserving all other bytes."""
    new = normalize_unicast_mac(new_mac)
    matches = [match for match in _FIELD.finditer(data) if int(match.group(1), 16) == field_id]
    if len(matches) != 1:
        raise ValueError("Selected board-info field is missing or duplicated")
    match = matches[0]
    before = match.group(2)
    old = normalize_unicast_mac(before.decode("ascii"))
    if old == new:
        raise ValueError("New MAC matches the selected field")
    after = new.upper().encode() if before.isupper() else new.encode()
    return MacEdit(match.start(2), before, after, data)
