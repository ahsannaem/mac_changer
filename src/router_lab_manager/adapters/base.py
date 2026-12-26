"""Adapter contract for verified router management implementations."""

from typing import Protocol

from router_lab_manager.models import MacInterface


class MacAdapter(Protocol):
    model: str
    firmware: str

    def capability(self, interface: MacInterface) -> tuple[bool, str]:
        """Whether an observed and tested management flow can change this MAC."""

    def read_mac(self, interface: MacInterface) -> str | None:
        """Read the current interface MAC without changing device settings."""
