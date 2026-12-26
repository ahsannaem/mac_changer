"""Read a known board-info path through an authorized SSH session."""

import base64
import hashlib

import paramiko


class _ConfirmHostKey(paramiko.MissingHostKeyPolicy):
    def __init__(self, confirm):
        self.confirm = confirm

    def missing_host_key(self, client, hostname, key):
        digest = base64.b64encode(hashlib.sha256(key.asbytes()).digest()).decode().rstrip("=")
        if not self.confirm(hostname, f"SHA256:{digest}"):
            raise paramiko.SSHException("SSH host key was not accepted")


def read_boardinfo(host: str, port: int, username: str, password: str, confirm_host_key) -> bytes:
    """Read only; credentials and file contents remain in memory."""
    client = paramiko.SSHClient()
    client.load_system_host_keys()
    client.set_missing_host_key_policy(_ConfirmHostKey(confirm_host_key))
    try:
        client.connect(host, port=port, username=username, password=password, timeout=5, auth_timeout=5, look_for_keys=False, allow_agent=False)
        _stdin, stdout, stderr = client.exec_command("cat /mnt/jffs2/hw_boardinfo", timeout=5)
        data = stdout.read(1_000_001)
        if len(data) > 1_000_000:
            raise ValueError("Board-info file exceeds the 1 MB read limit")
        if stdout.channel.recv_exit_status() != 0:
            raise OSError("Board-info read failed; the account may need an interactive privileged shell")
        return data
    finally:
        client.close()
