"""Read Huawei board information through the observed Telnet CLI flow."""

import telnetlib


class TelnetReadError(RuntimeError):
    pass


def _expect(connection, marker: bytes, timeout: float = 5) -> bytes:
    data = connection.read_until(marker, timeout=timeout)
    if marker not in data:
        raise TelnetReadError("Expected router prompt was not received")
    return data


def read_hw_boardinfo(host: str, username: str, password: str, *, port: int = 23) -> bytes:
    """Authenticate normally, enter the observed shell, and read one file."""
    if not username or not password or any(char in value for value in (username, password) for char in "\r\n"):
        raise ValueError("Username and password are required and cannot contain newlines")
    with telnetlib.Telnet(host, port, timeout=5) as connection:
        _expect(connection, b"Login:")
        connection.write(username.encode() + b"\r\n")
        _expect(connection, b"Password:")
        connection.write(password.encode() + b"\r\n")
        _expect(connection, b"WAP>")
        connection.write(b"su\r\n")
        _expect(connection, b"SU_WAP>")
        connection.write(b"shell\r\n")
        _expect(connection, b"WAP(Dopra Linux) #")
        connection.write(b"cat /mnt/jffs2/hw_boardinfo\r\n")
        response = _expect(connection, b"WAP(Dopra Linux) #")
        lines = response.splitlines()
        content = b"\n".join(line for line in lines if line.strip().startswith(b"obj.id")) + b"\n"
        if not content.strip():
            raise TelnetReadError("No board-info fields were returned")
        return content
