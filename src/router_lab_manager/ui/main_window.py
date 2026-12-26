"""Desktop preview for authorized router MAC changes."""

import tkinter as tk
from tkinter import filedialog, messagebox, ttk
import re

import paramiko

from router_lab_manager.adapters.gm220s import GM220SAdapter
from router_lab_manager.boardinfo import mac_fields, preview_field_edit
from router_lab_manager.dump import copy_dump, inspect_dump
from router_lab_manager.models import MacInterface, preview_mac_change
from router_lab_manager.transports.ssh import read_boardinfo
from router_lab_manager.transports.telnet import TelnetReadError, read_hw_boardinfo


class MainWindow(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Router Lab Manager")
        self.adapter = GM220SAdapter()
        self.interface = tk.StringVar(value=MacInterface.LAN.value)
        self.proposed = tk.StringVar()
        self.status = tk.StringVar(value="Enter a proposed MAC to preview capability.")
        self.dump_path = tk.StringVar()
        self.observed_mac = tk.StringVar()
        self.dump_status = tk.StringVar(value="Select an RT809H readout to inspect and back up.")
        self.ssh_host = tk.StringVar()
        self.ssh_port = tk.StringVar(value="22")
        self.ssh_user = tk.StringVar()
        self.ssh_password = tk.StringVar()
        self.ssh_status = tk.StringVar(value="SSH read is available when the router is reachable.")
        self.telnet_host = tk.StringVar(value="192.168.100.1")
        self.telnet_user = tk.StringVar()
        self.telnet_password = tk.StringVar()
        self.telnet_mac = tk.StringVar()
        self.telnet_status = tk.StringVar(value="Enter your router login, then select Read router.")
        self.current_router_mac = tk.StringVar(value="Not read yet")
        self.other_mac_fields = tk.StringVar(value="Read the router to see the available fields.")
        self.boardinfo_snapshot = None
        self.geometry("620x560")
        self.minsize(520, 460)
        tabs = ttk.Notebook(self)
        tabs.pack(fill="both", expand=True)
        telnet_frame = ttk.Frame(tabs, padding=24)
        tabs.add(telnet_frame, text="Change router MAC")
        ttk.Label(telnet_frame, text="Change router MAC", font=("Sans", 16, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, 6))
        ttk.Label(telnet_frame, text="Connect, review the current address, then preview a new one.").grid(row=1, column=0, columnspan=2, sticky="w", pady=(0, 18))
        for row, (label, variable) in enumerate((("Router address", self.telnet_host), ("Username", self.telnet_user), ("Password", self.telnet_password)), start=2):
            ttk.Label(telnet_frame, text=label).grid(row=row, column=0, sticky="w", padx=(0, 16), pady=6)
            ttk.Entry(telnet_frame, textvariable=variable, show="*" if label == "Password" else "").grid(row=row, column=1, sticky="ew", pady=6)
        ttk.Button(telnet_frame, text="Read router", command=self.read_telnet).grid(row=5, column=1, sticky="e", pady=(8, 18))
        ttk.Separator(telnet_frame).grid(row=6, column=0, columnspan=2, sticky="ew", pady=(0, 16))
        ttk.Label(telnet_frame, text="Current router MAC").grid(row=7, column=0, columnspan=2, sticky="w")
        ttk.Label(telnet_frame, textvariable=self.current_router_mac, font=("Sans", 14, "bold")).grid(row=8, column=0, columnspan=2, sticky="w", pady=(4, 16))
        ttk.Label(telnet_frame, text="New MAC address").grid(row=9, column=0, sticky="w", padx=(0, 16), pady=6)
        ttk.Entry(telnet_frame, textvariable=self.telnet_mac).grid(row=9, column=1, sticky="ew", pady=6)
        self.preview_button = ttk.Button(telnet_frame, text="Preview change", command=self.preview_telnet_mac, state="disabled")
        self.preview_button.grid(row=10, column=1, sticky="e", pady=(8, 16))
        ttk.Label(telnet_frame, textvariable=self.telnet_status, wraplength=540, justify="left").grid(row=11, column=0, columnspan=2, sticky="w")
        telnet_frame.columnconfigure(1, weight=1)
        frame = ttk.Frame(tabs, padding=16)
        tabs.add(frame, text="Advanced tools")
        for row, (label, value) in enumerate((
            ("Target", "192.168.1.1"),
            ("Model", self.adapter.model),
            ("Firmware", self.adapter.firmware),
        )):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=3)
            ttk.Label(frame, text=value).grid(row=row, column=1, sticky="w", pady=3)
        ttk.Label(frame, text="Interface").grid(row=3, column=0, sticky="w", pady=3)
        ttk.Combobox(frame, textvariable=self.interface, values=[item.value for item in MacInterface], state="readonly").grid(row=3, column=1, sticky="ew", pady=3)
        ttk.Label(frame, text="Proposed MAC").grid(row=4, column=0, sticky="w", pady=3)
        ttk.Entry(frame, textvariable=self.proposed).grid(row=4, column=1, sticky="ew", pady=3)
        ttk.Button(frame, text="Preview", command=self.preview).grid(row=5, column=1, sticky="e", pady=8)
        ttk.Label(frame, textvariable=self.status, wraplength=400, justify="left").grid(row=6, column=0, columnspan=2, sticky="w")
        ttk.Separator(frame).grid(row=7, column=0, columnspan=2, sticky="ew", pady=12)
        ttk.Label(frame, text="RT809H readout").grid(row=8, column=0, sticky="w", pady=3)
        ttk.Entry(frame, textvariable=self.dump_path).grid(row=8, column=1, sticky="ew", pady=3)
        ttk.Button(frame, text="Select file", command=self.select_dump).grid(row=9, column=1, sticky="e")
        ttk.Label(frame, text="Observed MAC").grid(row=10, column=0, sticky="w", pady=3)
        ttk.Entry(frame, textvariable=self.observed_mac).grid(row=10, column=1, sticky="ew", pady=3)
        ttk.Button(frame, text="Inspect and save backup", command=self.inspect_and_copy).grid(row=11, column=1, sticky="e", pady=8)
        ttk.Label(frame, textvariable=self.dump_status, wraplength=400, justify="left").grid(row=12, column=0, columnspan=2, sticky="w")
        ttk.Separator(frame).grid(row=13, column=0, columnspan=2, sticky="ew", pady=12)
        for row, (label, variable) in enumerate((("SSH host", self.ssh_host), ("SSH port", self.ssh_port), ("SSH user", self.ssh_user), ("SSH password", self.ssh_password)), start=14):
            ttk.Label(frame, text=label).grid(row=row, column=0, sticky="w", pady=3)
            ttk.Entry(frame, textvariable=variable, show="*" if label == "SSH password" else "").grid(row=row, column=1, sticky="ew", pady=3)
        ttk.Button(frame, text="Read board info (SSH)", command=self.read_ssh).grid(row=18, column=1, sticky="e", pady=8)
        ttk.Label(frame, textvariable=self.ssh_status, wraplength=400, justify="left").grid(row=19, column=0, columnspan=2, sticky="w")
        frame.columnconfigure(1, weight=1)
        ttk.Separator(frame).grid(row=20, column=0, columnspan=2, sticky="ew", pady=12)
        ttk.Label(frame, text="Other MAC fields (roles unverified)").grid(row=21, column=0, columnspan=2, sticky="w")
        ttk.Label(frame, textvariable=self.other_mac_fields, wraplength=500, justify="left").grid(row=22, column=0, columnspan=2, sticky="w")

    def read_telnet(self):
        self.boardinfo_snapshot = None
        self.current_router_mac.set("Not read yet")
        self.preview_button.state(["disabled"])
        try:
            data = read_hw_boardinfo(self.telnet_host.get(), self.telnet_user.get(), self.telnet_password.get())
            fields = mac_fields(data)
            self.boardinfo_snapshot = data
            self.other_mac_fields.set("\n".join(f"0x{field_id:08x}  {mac}" for field_id, mac in fields.items() if field_id != 10) or "None observed")
            if 10 not in fields:
                self.telnet_status.set("Router read completed, but its main MAC field was not found. No change is available.")
                return
            self.current_router_mac.set(fields[10])
            self.preview_button.state(["!disabled"])
            self.telnet_status.set("Router read successfully. Enter the new MAC address to preview your change.")
        except (ValueError, OSError, EOFError, TelnetReadError) as exc:
            self.telnet_status.set(f"Could not read the router: {exc}")
        finally:
            self.telnet_password.set("")

    def preview_telnet_mac(self):
        if self.boardinfo_snapshot is None:
            self.telnet_status.set("Select Read router first.")
            return
        try:
            plan = preview_field_edit(self.boardinfo_snapshot, 10, self.telnet_mac.get())
            self.telnet_status.set(f"Preview: {plan.before.decode()} → {plan.after.decode()}\nThis is a preview. The router has not been changed.")
        except ValueError as exc:
            self.telnet_status.set(str(exc))

    def read_ssh(self):
        try:
            port = int(self.ssh_port.get())
            if not 1 <= port <= 65535:
                raise ValueError("SSH port must be between 1 and 65535")
            data = read_boardinfo(
                self.ssh_host.get(), port, self.ssh_user.get(), self.ssh_password.get(),
                lambda host, fingerprint: messagebox.askyesno("Verify SSH host key", f"Confirm this key matches PuTTY for {host}:\n{fingerprint}"),
            )
            macs = sorted(set(re.findall(rb"(?i)(?:[0-9a-f]{2}:){5}[0-9a-f]{2}", data)))
            self.ssh_status.set(f"Read {len(data)} bytes in memory. MAC candidates: {', '.join(mac.decode() for mac in macs) or 'none found'}")
        except (ValueError, OSError, paramiko.SSHException) as exc:
            self.ssh_status.set(f"SSH read unavailable: {exc}")
        finally:
            self.ssh_password.set("")

    def select_dump(self):
        path = filedialog.askopenfilename(title="Select RT809H chip readout")
        if path:
            self.dump_path.set(path)

    def inspect_and_copy(self):
        from pathlib import Path

        source = Path(self.dump_path.get())
        if not source.is_file():
            self.dump_status.set("Select an existing chip readout file.")
            return
        try:
            report = inspect_dump(source, self.observed_mac.get())
        except (ValueError, OSError) as exc:
            self.dump_status.set(str(exc))
            return
        destination = filedialog.asksaveasfilename(
            title="Save unchanged backup", initialfile=source.stem + ".backup" + source.suffix,
        )
        if not destination:
            return
        try:
            copy_hash = copy_dump(source, Path(destination))
        except (OSError, ValueError) as exc:
            self.dump_status.set(str(exc))
            return
        offsets = ", ".join(f"0x{item['offset']:x} ({item['representation']})" for item in report["matches"])
        self.dump_status.set(
            f"Unchanged backup: {destination}\n"
            f"SHA-256: {copy_hash}\n"
            f"MAC matches: {offsets or 'none; check the observed MAC or device profile'}"
        )

    def preview(self):
        interface = MacInterface(self.interface.get())
        supported, reason = self.adapter.capability(interface)
        try:
            plan = preview_mac_change(
                target_ip="192.168.1.1", model=self.adapter.model,
                firmware=self.adapter.firmware, interface=interface,
                current_mac=self.adapter.read_mac(interface),
                proposed_mac=self.proposed.get(), supported=supported, reason=reason,
            )
        except ValueError as exc:
            self.status.set(str(exc))
            return
        self.status.set(
            f"{plan.interface.value.upper()} MAC → {plan.proposed_mac}\n"
            f"Current MAC: {plan.current_mac or 'not verified'}\n"
            f"Change available: {'yes' if plan.supported else 'no'}\n{plan.reason}"
        )


def main():
    MainWindow().mainloop()


if __name__ == "__main__":
    main()
