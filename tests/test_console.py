from router_lab_manager.main import format_discovery


def test_console_shows_unconfirmed_identity_and_port_evidence():
    output = format_discovery({
        "target_ip": "192.168.1.12", "reachability": "confirmed_tcp",
        "target_neighbor_mac": "f0:10:ab:e5:83:08", "serial_number": None,
        "management_protocols": {"http": {"port": 80, "status": "open"}},
    })
    assert "192.168.1.12" in output
    assert "f0:10:ab:e5:83:08" in output
    assert "Serial        unconfirmed" in output
    assert "HTTP:80 open" in output
