import pytest

from router_lab_manager.adapters.gm220s import GM220SAdapter
from router_lab_manager.models import MacInterface, preview_mac_change
from router_lab_manager.validators import normalize_unicast_mac


@pytest.mark.parametrize("value", ["", "01:00:00:00:00:00", "ff:ff:ff:ff:ff:ff", "00:00:00:00:00:00", "02-00-00-00-00-01"])
def test_invalid_mac_rejected(value):
    with pytest.raises(ValueError):
        normalize_unicast_mac(value)


def test_unverified_gm220_change_is_not_available():
    adapter = GM220SAdapter()
    supported, reason = adapter.capability(MacInterface.WAN)
    plan = preview_mac_change(target_ip="192.168.1.1", model=adapter.model, firmware=adapter.firmware, interface=MacInterface.WAN, current_mac=None, proposed_mac="02:AB:CD:00:00:01", supported=supported, reason=reason)
    assert plan.proposed_mac == "02:ab:cd:00:00:01"
    assert not plan.supported
    assert plan.current_mac is None
