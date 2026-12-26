"""Conservative, unauthenticated discovery of one authorized IPv4 target."""

import http.client
import ipaddress
import socket
import subprocess
from concurrent.futures import ThreadPoolExecutor
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlsplit
from xml.etree import ElementTree

from .adapters.gm220s import GM220SAdapter
from .management import assess_management

PORTS = {22: "ssh", 23: "telnet", 80: "http", 443: "https", 7547: "tcp_7547_listener"}
TIMEOUT = 1.5


def _local_mac(interface: str) -> str | None:
    if not interface or "/" in interface or interface in {".", ".."}:
        return None
    try:
        return (Path("/sys/class/net") / interface / "address").read_text().strip()
    except OSError:
        return None


def _neighbor_mac(target: str) -> str | None:
    try:
        rows = Path("/proc/net/arp").read_text().splitlines()[1:]
        for row in rows:
            fields = row.split()
            if len(fields) >= 6 and fields[0] == target and fields[3] != "00:00:00:00:00:00":
                return fields[3]
    except OSError:
        pass
    return None


def _tcp_status(target: str, port: int) -> str:
    try:
        with socket.create_connection((target, port), TIMEOUT):
            return "open"
    except ConnectionRefusedError:
        return "closed"
    except TimeoutError:
        return "timeout_or_filtered"
    except OSError as exc:
        return f"unavailable: {exc.strerror or type(exc).__name__}"


def _http_headers(target: str) -> tuple[dict | None, str | None]:
    connection = http.client.HTTPConnection(target, 80, timeout=TIMEOUT)
    try:
        connection.request("HEAD", "/")
        response = connection.getresponse()
        return {"status": response.status, "headers": dict(response.getheaders())}, None
    except (OSError, http.client.HTTPException) as exc:
        return None, f"{type(exc).__name__}: {exc}"
    finally:
        connection.close()


def _telnet_banner(target: str) -> str | None:
    try:
        import telnetlib

        with telnetlib.Telnet(target, 23, timeout=TIMEOUT) as connection:
            banner = connection.read_until(b"Login:", timeout=TIMEOUT).decode("ascii", "ignore")
            return "Huawei Home Gateway" if "Huawei Home Gateway" in banner else None
    except (ImportError, OSError, EOFError):
        return None


def _gm220_identity(target: str) -> dict | None:
    connection = http.client.HTTPConnection(target, 80, timeout=TIMEOUT)
    try:
        connection.request("GET", "/template.gch")
        response = connection.getresponse()
        if response.status != 200:
            return None
        return GM220SAdapter.parse_identity(response.read(250_000).decode("utf-8", "replace"))
    except (OSError, http.client.HTTPException):
        return None
    finally:
        connection.close()


class _PasswordInput(HTMLParser):
    def __init__(self):
        super().__init__()
        self.found = False

    def handle_starttag(self, tag, attrs):
        if tag == "input" and dict(attrs).get("type", "").lower() == "password":
            self.found = True


def _login_page(target: str) -> str:
    """Observe a same-host login form; never submit credentials."""
    connection = http.client.HTTPConnection(target, 80, timeout=TIMEOUT)
    try:
        connection.request("GET", "/")
        response = connection.getresponse()
        if response.status in (301, 302, 303, 307, 308):
            location = response.getheader("Location", "")
            parts = urlsplit(location)
            if parts.scheme or parts.netloc or not location.startswith("/"):
                return "unconfirmed"
            connection.close()
            connection = http.client.HTTPConnection(target, 80, timeout=TIMEOUT)
            connection.request("GET", location)
            response = connection.getresponse()
        if response.status != 200:
            return "unconfirmed"
        parser = _PasswordInput()
        parser.feed(response.read(100_000).decode("utf-8", "replace"))
        return "observed" if parser.found else "not_observed"
    except (OSError, http.client.HTTPException):
        return "unconfirmed"
    finally:
        connection.close()


def discover(target: str, interface: str = "eth0") -> dict:
    target = str(ipaddress.IPv4Address(target))
    protocols = {name: {"port": port, "status": _tcp_status(target, port)} for port, name in PORTS.items()}
    headers, http_error = _http_headers(target) if protocols["http"]["status"] == "open" else (None, None)
    server = headers["headers"].get("Server") if headers else None
    telnet_banner = _telnet_banner(target) if protocols["telnet"]["status"] == "open" else None
    identity = _gm220_identity(target) if server and "Mini web server" in server else None
    login_page = _login_page(target) if protocols["http"]["status"] == "open" else "unconfirmed"
    return {
        "target_ip": target,
        "reachability": "confirmed_tcp" if any(p["status"] == "open" for p in protocols.values()) else "not_confirmed",
        "local_interface": interface,
        "local_interface_mac": _local_mac(interface),
        "target_neighbor_mac": _neighbor_mac(target),
        "serial_number": identity.get("serial_number") if identity else None,
        "model": identity.get("model") if identity else None,
        "firmware": identity.get("firmware") if identity else None,
        "http": {"response": headers, "error": http_error},
        "http_login_page": login_page,
        "management_access": assess_management(protocols, login_page),
        "management_protocols": protocols,
        "manufacturer": {"value": None, "status": "unverified", "server_header": server},
        "telnet_banner": telnet_banner,
        "capabilities": {
            "read_only_http_discovery": "available" if headers else "not_confirmed",
            "authenticated_management": "not_tested",
            "mac_override": "not_tested",
            "tr069_client": "not_tested",
        },
    }


def discover_network(network: str, interface: str = "eth0") -> list[dict]:
    """Use Nmap host discovery when available, then inspect each found host."""
    subnet = ipaddress.IPv4Network(network, strict=False)
    if subnet.num_addresses > 256:
        raise ValueError("Discovery is limited to at most 256 addresses")
    try:
        scan = subprocess.run(
            ["nmap", "-sn", "-n", "-e", interface, "-oX", "-", str(subnet)],
            capture_output=True, text=True, timeout=30, check=True,
        )
        hosts = {}
        for host in ElementTree.fromstring(scan.stdout).findall("host"):
            if host.find("status").get("state") != "up":
                continue
            addresses = {item.get("addrtype"): item for item in host.findall("address")}
            if addresses.get("ipv4") is not None:
                mac = addresses.get("mac")
                hosts[addresses["ipv4"].get("addr")] = (mac.get("addr"), mac.get("vendor")) if mac is not None else (None, None)
    except (FileNotFoundError, subprocess.SubprocessError, ElementTree.ParseError, AttributeError):
        hosts = None
    with ThreadPoolExecutor(max_workers=32) as pool:
        addresses = hosts if hosts is not None else (str(address) for address in subnet.hosts())
        results = list(pool.map(lambda address: discover(str(address), interface), addresses))
    for result in results:
        if hosts is not None:
            mac, vendor = hosts[result["target_ip"]]
            if mac:
                result["target_neighbor_mac"] = mac.lower()
            if vendor:
                result["manufacturer"]["oui_vendor"] = vendor
            if result["reachability"] == "not_confirmed":
                result["reachability"] = "confirmed_host_discovery"
        elif result.get("target_neighbor_mac") and result["reachability"] == "not_confirmed":
            result["reachability"] = "confirmed_neighbor"
    return results if hosts is not None else [result for result in results if result["reachability"] == "confirmed_tcp" or result.get("target_neighbor_mac")]
