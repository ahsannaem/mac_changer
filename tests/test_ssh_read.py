from unittest.mock import MagicMock, patch

from router_lab_manager.transports.ssh import read_boardinfo


def test_ssh_reader_uses_fixed_read_only_command():
    client = MagicMock()
    stdout = MagicMock()
    stdout.read.return_value = b"mac=02:00:00:00:00:01\n"
    stdout.channel.recv_exit_status.return_value = 0
    client.exec_command.return_value = (None, stdout, None)
    with patch("router_lab_manager.transports.ssh.paramiko.SSHClient", return_value=client):
        assert read_boardinfo("192.168.100.1", 22, "user", "secret", lambda *_: True).startswith(b"mac=")
    client.exec_command.assert_called_once_with("cat /mnt/jffs2/hw_boardinfo", timeout=5)
    client.close.assert_called_once()
