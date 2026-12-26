"""Reviewable plans for authorized router changes."""

from dataclasses import dataclass
from enum import Enum

from .validators import normalize_unicast_mac


class MacInterface(str, Enum):
    WAN = "wan"
    LAN = "lan"
    WIFI = "wifi"


@dataclass(frozen=True)
class MacChangePreview:
    target_ip: str
    model: str
    firmware: str
    interface: MacInterface
    current_mac: str | None
    proposed_mac: str
    supported: bool
    reason: str


def preview_mac_change(
    *, target_ip: str, model: str, firmware: str, interface: MacInterface,
    current_mac: str | None, proposed_mac: str, supported: bool, reason: str,
) -> MacChangePreview:
    proposed = normalize_unicast_mac(proposed_mac)
    current = normalize_unicast_mac(current_mac) if current_mac else None
    if current == proposed:
        raise ValueError("The proposed MAC already matches the current MAC")
    if not reason:
        raise ValueError("A capability reason is required")
    return MacChangePreview(target_ip, model, firmware, interface, current, proposed, supported, reason)
