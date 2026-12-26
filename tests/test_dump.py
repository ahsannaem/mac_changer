import hashlib

import pytest

from router_lab_manager.dump import copy_dump, inspect_dump


def test_dump_finds_known_mac_and_copies_without_changes(tmp_path):
    mac = bytes.fromhex("44e6b0d12dc0")
    original = tmp_path / "chip.bin"
    data = b"\x00" * 8 + mac + b"\xff" * 4 + b"44:E6:B0:D1:2D:C0"
    original.write_bytes(data)
    report = inspect_dump(original, "44:E6:B0:D1:2D:C0")
    assert {item["offset"] for item in report["matches"]} == {8, 18}
    assert report["extracted_offset"] is None
    extracted = inspect_dump(original, offset=8)
    assert extracted["extracted_mac"] == "44:e6:b0:d1:2d:c0"
    backup = tmp_path / "chip.copy.bin"
    assert copy_dump(original, backup) == hashlib.sha256(data).hexdigest()
    assert backup.read_bytes() == data
    with pytest.raises(FileExistsError):
        copy_dump(original, backup)
