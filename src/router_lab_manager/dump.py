"""Inspect a user-supplied chip dump and preserve an unchanged copy."""

import argparse
import hashlib
import json
from pathlib import Path

from .validators import normalize_unicast_mac


def inspect_dump(source: Path, expected_mac: str | None = None, *, offset: int | None = None, reverse_bytes: bool = False) -> dict:
    """Read a MAC at a known offset or locate an independently observed MAC."""
    data = source.read_bytes()
    if offset is None and expected_mac is None:
        raise ValueError("Provide an observed MAC or a verified offset")
    extracted_mac = None
    if offset is not None:
        if offset < 0 or offset + 6 > len(data):
            raise ValueError("MAC offset is outside the dump")
        octets = data[offset:offset + 6]
        if reverse_bytes:
            octets = octets[::-1]
        extracted_mac = normalize_unicast_mac(octets.hex(":"))
    mac = normalize_unicast_mac(expected_mac) if expected_mac else extracted_mac
    if expected_mac and extracted_mac and mac != extracted_mac:
        raise ValueError("MAC at the supplied offset does not match the observed MAC")
    raw = bytes.fromhex(mac.replace(":", ""))
    patterns = {
        "binary": raw,
        "binary_reversed": raw[::-1],
        "text_colon_lower": mac.encode("ascii"),
        "text_colon_upper": mac.upper().encode("ascii"),
        "text_plain_lower": mac.replace(":", "").encode("ascii"),
        "text_plain_upper": mac.replace(":", "").upper().encode("ascii"),
    }
    matches = []
    for representation, pattern in patterns.items():
        start = 0
        while (found_offset := data.find(pattern, start)) >= 0:
            matches.append({"offset": found_offset, "representation": representation})
            start = found_offset + 1
    matches.sort(key=lambda item: (item["offset"], item["representation"]))
    return {
        "source": str(source.resolve()),
        "size": len(data),
        "sha256": hashlib.sha256(data).hexdigest(),
        "expected_mac": mac,
        "extracted_mac": extracted_mac,
        "extracted_offset": offset,
        "matches": matches,
    }


def copy_dump(source: Path, destination: Path) -> str:
    """Create a byte-for-byte copy, refusing to overwrite an existing file."""
    if not source.is_file():
        raise ValueError("Source must be an existing file")
    if destination.exists() or destination.is_symlink():
        raise FileExistsError(f"Destination already exists: {destination}")
    source_hash = hashlib.sha256()
    copy_hash = hashlib.sha256()
    try:
        with source.open("rb") as original, destination.open("xb") as copied:
            for block in iter(lambda: original.read(1024 * 1024), b""):
                source_hash.update(block)
                copied.write(block)
        with destination.open("rb") as copied:
            for block in iter(lambda: copied.read(1024 * 1024), b""):
                copy_hash.update(block)
        if source_hash.digest() != copy_hash.digest():
            raise OSError("Copy verification failed")
    except BaseException:
        destination.unlink(missing_ok=True)
        raise
    return copy_hash.hexdigest()


def main() -> None:
    parser = argparse.ArgumentParser(description="Find an observed MAC in a chip dump and save an unchanged copy")
    parser.add_argument("source", type=Path, help="Binary file read from the chip")
    parser.add_argument("--mac", help="MAC observed on the router")
    parser.add_argument("--offset", type=lambda value: int(value, 0), help="Verified byte offset containing the binary MAC (decimal or 0x hex)")
    parser.add_argument("--reverse-bytes", action="store_true", help="Interpret six bytes at --offset in reverse order")
    parser.add_argument("--copy-to", type=Path, required=True, help="New backup file path; never overwritten")
    args = parser.parse_args()
    if args.mac is None and args.offset is None:
        parser.error("provide --mac or --offset")
    if args.reverse_bytes and args.offset is None:
        parser.error("--reverse-bytes requires --offset")
    report = inspect_dump(args.source, args.mac, offset=args.offset, reverse_bytes=args.reverse_bytes)
    report["copy_sha256"] = copy_dump(args.source, args.copy_to)
    report["copy"] = str(args.copy_to.resolve())
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
