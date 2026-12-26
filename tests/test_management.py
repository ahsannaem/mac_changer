from router_lab_manager.management import assess_management


def test_management_assessment_does_not_claim_authentication():
    ports = {name: {"status": value} for name, value in {"http": "open", "https": "closed", "ssh": "open", "telnet": "closed"}.items()}
    result = assess_management(ports, "observed")
    assert result["http"] == "login_observed"
    assert result["ssh"] == "reachable_credentials_required"
    assert result["programmer"] == "last_resort"
