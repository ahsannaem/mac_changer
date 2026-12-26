"""Validation for proposed router MAC changes."""

import re


_MAC = re.compile(r"^(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}$")


def normalize_unicast_mac(value: str) -> str:
    """Return a canonical unicast MAC suitable for a router interface."""
    if not _MAC.fullmatch(value):
        raise ValueError("MAC must contain six hexadecimal pairs separated by colons")
    octets = bytes.fromhex(value.replace(":", ""))
    if octets == b"\x00" * 6 or octets == b"\xff" * 6:
        raise ValueError("The all-zero and broadcast MAC addresses are invalid")
    if octets[0] & 1:
        raise ValueError("A router interface MAC must be unicast")
    return value.lower()
