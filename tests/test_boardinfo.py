import pytest

from router_lab_manager.boardinfo import mac_fields, preview_field_edit, preview_mac_edit


def test_mac_edit_changes_only_one_text_value():
    original = b"mode=2\nmac=44:E6:B0:D1:2D:C0\nfirmware=COMMON\n"
    plan = preview_mac_edit(original, "44:E6:B0:D1:2D:C0", "02:AA:BB:CC:DD:EE")
    assert plan.output() == b"mode=2\nmac=02:AA:BB:CC:DD:EE\nfirmware=COMMON\n"
    assert len(plan.output()) == len(original)


def test_mac_edit_rejects_ambiguous_occurrences():
    with pytest.raises(ValueError, match="found 2"):
        preview_mac_edit(b"44:E6:B0:D1:2D:C0 44:E6:B0:D1:2D:C0", "44:E6:B0:D1:2D:C0", "02:AA:BB:CC:DD:EE")


def test_field_edit_preserves_other_boardinfo_values():
    original = b'obj.id = "0x0000000a" ; obj.value = "C0:7E:40:C1:2B:66";\nobj.id = "0x0000000b" ; obj.value = "70:C7:F2:48:D3:D0";\n'
    assert mac_fields(original) == {10: "c0:7e:40:c1:2b:66", 11: "70:c7:f2:48:d3:d0"}
    plan = preview_field_edit(original, 10, "02:aa:bb:cc:dd:ee")
    assert plan.output() == original.replace(b"C0:7E:40:C1:2B:66", b"02:AA:BB:CC:DD:EE")
