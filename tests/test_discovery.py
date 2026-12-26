from unittest.mock import MagicMock, patch

import pytest

from router_lab_manager.discovery import _telnet_banner, discover, discover_network


def test_discovery_reports_only_observed_capabilities():
    with patch("router_lab_manager.discovery._login_page", return_value="observed"), patch("router_lab_manager.discovery._tcp_status", side_effect=lambda _ip, port: "open" if port == 80 else "closed"), patch(
        "router_lab_manager.discovery._http_headers", return_value=({"status": 200, "headers": {"Server": "LabServer"}}, None)
    ), patch("router_lab_manager.discovery._local_mac", return_value="02:00:00:00:00:01"), patch(
        "router_lab_manager.discovery._neighbor_mac", return_value=None
    ):
        result = discover("192.168.1.1")
    assert result["reachability"] == "confirmed_tcp"
    assert result["manufacturer"]["value"] is None
    assert result["serial_number"] is None
    assert result["http_login_page"] == "observed"
    assert result["manufacturer"]["server_header"] == "LabServer"
    assert result["capabilities"]["mac_override"] == "not_tested"
    assert result["capabilities"]["tr069_client"] == "not_tested"
    assert result["management_protocols"]["tcp_7547_listener"]["port"] == 7547


def test_non_ip_target_rejected_without_network_probe():
    with patch("router_lab_manager.discovery._tcp_status") as probe:
        with pytest.raises(ValueError):
            discover("router.example")
        probe.assert_not_called()


def test_network_discovery_keeps_only_responsive_hosts():
    def fake_discover(ip, interface):
        return {"target_ip": ip, "reachability": "confirmed_tcp" if ip.endswith(".1") else "not_confirmed"}

    with patch("router_lab_manager.discovery.discover", side_effect=fake_discover), patch("router_lab_manager.discovery.subprocess.run", side_effect=FileNotFoundError):
        assert discover_network("192.0.2.0/30") == [{"target_ip": "192.0.2.1", "reachability": "confirmed_tcp"}]
    with pytest.raises(ValueError):
        discover_network("192.0.2.0/23")


def test_network_discovery_keeps_nmap_hosts_without_open_ports():
    xml = '<nmaprun><host><status state="up"/><address addr="192.0.2.2" addrtype="ipv4"/><address addr="02:00:00:00:00:02" addrtype="mac" vendor="Example Vendor"/></host></nmaprun>'
    result = {"target_ip": "192.0.2.2", "reachability": "not_confirmed", "target_neighbor_mac": None, "manufacturer": {"value": None, "status": "unverified"}}
    with patch("router_lab_manager.discovery.subprocess.run", return_value=type("Scan", (), {"stdout": xml})()), patch("router_lab_manager.discovery.discover", return_value=result):
        found = discover_network("192.0.2.0/30")[0]
        assert found["target_neighbor_mac"] == "02:00:00:00:00:02"
        assert found["reachability"] == "confirmed_host_discovery"
        assert found["manufacturer"]["oui_vendor"] == "Example Vendor"


def test_telnet_banner_is_only_a_claimed_identity():
    connection = MagicMock()
    connection.__enter__.return_value.read_until.return_value = b"Welcome Visiting Huawei Home Gateway\r\nLogin:"
    with patch("telnetlib.Telnet", return_value=connection):
        assert _telnet_banner("192.168.100.1") == "Huawei Home Gateway"
