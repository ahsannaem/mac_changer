from router_lab_manager.adapters.gm220s import GM220SAdapter


def test_identity_table_requires_matching_model():
    html = "<table><tr><td>Model</td><td>GM220-S XPON</td></tr><tr><td>serial Number</td><td>SN123</td></tr><tr><td>software Version</td><td>V9.0.10P1T1</td></tr></table>"
    assert GM220SAdapter.parse_identity(html) == {"model": "GM220-S XPON", "firmware": "V9.0.10P1T1", "serial_number": "SN123"}
    assert GM220SAdapter.parse_identity(html.replace("GM220-S XPON", "Other")) is None
