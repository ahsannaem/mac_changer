"""Read-only assessment of available router management paths."""


def assess_management(protocols: dict, http_login_page: str) -> dict[str, str]:
    def status(name: str) -> str:
        return protocols[name]["status"]

    return {
        "http": "login_observed" if status("http") == "open" and http_login_page == "observed" else
                "reachable_auth_unknown" if status("http") == "open" else status("http"),
        "https": "reachable_auth_unknown" if status("https") == "open" else status("https"),
        "ssh": "reachable_credentials_required" if status("ssh") == "open" else status("ssh"),
        "telnet": "reachable_credentials_required" if status("telnet") == "open" else status("telnet"),
        "serial": "requires_physical_console_check",
        "programmer": "last_resort",
    }
