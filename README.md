# Router Lab Manager

Phase 1 provides a read-only, single-target discovery CLI. It opens TCP connections only to the supplied IPv4 address on ports 22, 23, 80, 443 and 7547, and sends an HTTP `HEAD /` request only when port 80 accepts a connection. It does not authenticate or change device settings.

```sh
python3 -m venv .venv
PYTHONPATH=src .venv/bin/python -m router_lab_manager.main 192.168.1.1
```

The CLI prints a readable device summary by default; add `--json` for machine-readable output. A timeout or blocked local network is reported as unconfirmed; it does not imply the device lacks a service. Port 7547 measures only whether the router accepts an inbound TCP connection there; it does not determine whether the router's outbound TR-069 client is available. The local interface MAC describes the Kali host. The target neighbor MAC comes from the local ARP cache and may be absent.

For several devices on an explicitly authorized small subnet, use `PYTHONPATH=src python3 -m router_lab_manager.main --network 192.168.1.0/24`. This bounded scan uses Nmap host discovery when raw socket access is available, then checks management ports on every discovered host. Without raw socket access it falls back to TCP and local neighbor observations, which can miss hosts that expose no checked service. Each result includes observed management port status and neighbor MAC. Nmap's MAC-prefix company label is shown as an unverified clue, not as a confirmed manufacturer. A discovered host is not necessarily a router. Model, firmware, and serial are filled only when a verified model-specific page is available; otherwise they are `null`. The GM220-S device information parser is based on an observed authenticated page, so unauthenticated scans may leave its serial unconfirmed.

Discovery also reports whether it observed an HTTP login form (`http_login_page`). It checks at most one same-host redirect and never submits credentials. The scan uses the local subnet and local Nmap MAC vendor database; it makes no internet requests and stores no results between runs. `observed` means a login form was seen, not that authentication succeeded.

`management_access` summarizes the checked HTTP, HTTPS, SSH and Telnet interfaces. An open interface is only a candidate read path; it does not establish authenticated access or chip-dump capability. Physical serial access is listed as a separate check, and the chip programmer is listed last. No passwords are guessed or submitted during discovery.

The desktop window also has a read-only SSH button for the operator-reported `/mnt/jffs2/hw_boardinfo` path. It accepts host, port, user, and password locally, asks the operator to compare an unknown host-key fingerprint with PuTTY, and reads only into memory. The password field is cleared afterward. If the account needs the interactive `su`/`shell` sequence, this first SSH read may report that access is unavailable. No SSH write action is enabled until the file layout and post-write verification are established. Run the GUI on a computer that can actually reach the router's SSH address.

For the observed Huawei at `192.168.100.1`, PuTTY actually uses Telnet port 23. The first **Change router MAC** tab asks for the router address and normal login, reads `/mnt/jffs2/hw_boardinfo` through the observed CLI prompts, shows the router MAC, and previews a new address. Technical object IDs and other MACs are kept under **Advanced tools**; their interface roles have not been verified. The observed local-network MAC matches field `0x0000000a`. Telnet credentials travel unencrypted on the local network. The password field is cleared after a read. No router write button is enabled until an exact file-preserving write and read-back verification path is established.

Run regression tests with `PYTHONPATH=src pytest -q` when pytest is available.

Phase 2 HTTP transport requires HTTPX and BeautifulSoup. From a regular Kali terminal with package access, install the project into its virtual environment with `.venv/bin/pip install -e .`. `ManagementHttp.login` submits an observed POST form on the authorized host, retains session cookies, and checks an operator supplied marker on an observed protected page. The actual GM220-S login paths, field names, marker, and adapter still require authorized device observations. Do not put credentials in source files or test fixtures.

The desktop MAC preview uses Tkinter and can be launched with `PYTHONPATH=src python3 -m router_lab_manager.ui.main_window`. It validates a proposed unicast MAC and shows the current compatibility status. For GM220-S XPON firmware V9.0.10P1T1, MAC changes remain unavailable because no supported override control or authenticated change endpoint has been verified. The preview does not send configuration changes.

Inspect a chip readout and create an unchanged backup with:

```sh
PYTHONPATH=src python3 -m router_lab_manager.dump chip.bin --mac 44:E6:B0:D1:2D:C0 --copy-to chip.backup.bin
```

The report lists exact binary, reverse-byte, and text matches with byte offsets and SHA-256 hashes. If a chip layout provides a verified MAC offset, use `--offset 0x1234` to read the MAC directly; `--reverse-bytes` supports verified reverse-byte storage. The command never overwrites a backup. A match does not establish which location is authoritative, and this command does not create a modified flash image.

The desktop window has an **RT809H readout** section for the same file handoff. Select the file saved by RT809H software, enter the observed MAC, and choose a new backup file name. It displays the copy hash and match offsets. The RT809H software remains responsible for chip reading, writing, and hardware verification; Router Lab Manager does not send USB commands to the programmer.

## MAC change workflow

For each discovered router, check verified authorized software paths first: management web interface or export, SSH, and any other documented model-specific interface. A physically attached serial console can be checked when available. A configuration export must be identified as such; it is not assumed to be a full flash image. Only when no verified software path can read and write the required identifier data should the tool offer the RT809H chip programmer file handoff. Every proposed change requires a model-specific profile, uniqueness check against operator-supplied fleet data, exact preview, and post-write verification. Discovery results are not retained between scans.
