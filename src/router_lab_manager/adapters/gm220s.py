"""GM220-S XPON compatibility record for observed firmware."""

from router_lab_manager.models import MacInterface
from bs4 import BeautifulSoup


class GM220SAdapter:
    model = "GM220-S XPON"
    firmware = "V9.0.10P1T1"

    def capability(self, interface: MacInterface) -> tuple[bool, str]:
        return False, (
            f"No {interface.value.upper()} MAC override control or authenticated change "
            "endpoint has been verified on this firmware"
        )

    def read_mac(self, interface: MacInterface) -> str | None:
        return None

    @staticmethod
    def parse_identity(html: str) -> dict | None:
        fields = {}
        for row in BeautifulSoup(html, "html.parser").find_all("tr"):
            cells = row.find_all(["td", "th"], recursive=False)
            if len(cells) == 2:
                fields[cells[0].get_text(" ", strip=True).lower()] = cells[1].get_text(" ", strip=True)
        if fields.get("model") != "GM220-S XPON":
            return None
        return {"model": fields["model"], "firmware": fields.get("software version"), "serial_number": fields.get("serial number")}
