import argparse
import json

from .discovery import discover, discover_network


def format_discovery(result: dict | list[dict]) -> str:
    devices = result if isinstance(result, list) else [result]
    lines = [f"Router Lab Manager — {len(devices)} device(s) observed"]
    for device in devices:
        ports = device["management_protocols"]
        access = ", ".join(
            f"{name.upper()}:{entry['port']} {entry['status']}"
            for name, entry in ports.items()
        )
        lines.extend([
            "",
            f"{device['target_ip']}  [{device['reachability']}]",
            f"  Neighbor MAC  {device.get('target_neighbor_mac') or 'unconfirmed'}",
            f"  MAC vendor    {device.get('manufacturer', {}).get('oui_vendor') or 'unconfirmed'} (OUI clue)",
            f"  Model         {device.get('model') or 'unconfirmed'}",
            f"  Firmware      {device.get('firmware') or 'unconfirmed'}",
            f"  Serial        {device.get('serial_number') or 'unconfirmed'}",
            f"  HTTP login    {device.get('http_login_page') or 'unconfirmed'}",
            f"  Telnet banner {device.get('telnet_banner') or 'unconfirmed'}",
            f"  Access        {access}",
        ])
        if device.get("management_access"):
            checks = ", ".join(f"{name}: {state}" for name, state in device["management_access"].items() if name not in ("serial", "programmer"))
            lines.append(f"  Mgmt check    {checks}")
            lines.append("  Fallback      serial console (physical), then chip programmer")
    return "\n".join(lines)


def main() -> None:
    parser = argparse.ArgumentParser(description="Read-only router and management-service discovery")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("target", nargs="?", help="Explicitly authorized IPv4 target")
    group.add_argument("--network", help="Explicitly authorized IPv4 subnet, up to 256 addresses")
    parser.add_argument("--interface", default="eth0", help="Local interface (default: eth0)")
    parser.add_argument("--json", action="store_true", help="Print machine-readable JSON")
    args = parser.parse_args()
    result = discover_network(args.network, args.interface) if args.network else discover(args.target, args.interface)
    print(json.dumps(result, indent=2, sort_keys=True) if args.json else format_discovery(result))


if __name__ == "__main__":
    main()
