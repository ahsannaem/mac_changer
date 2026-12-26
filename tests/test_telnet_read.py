from unittest.mock import MagicMock, patch

from router_lab_manager.transports.telnet import read_hw_boardinfo


def test_telnet_reader_uses_observed_prompts_and_only_reads():
    session = MagicMock()
    session.read_until.side_effect = [
        b"Login:", b"Password:", b"WAP>", b"SU_WAP>", b"WAP(Dopra Linux) #",
        b'cat /mnt/jffs2/hw_boardinfo\r\nobj.id = "0x0000000a" ; obj.value = "02:00:00:00:00:01";\r\nWAP(Dopra Linux) #',
    ]
    connection = MagicMock()
    connection.__enter__.return_value = session
    with patch("router_lab_manager.transports.telnet.telnetlib.Telnet", return_value=connection):
        data = read_hw_boardinfo("192.168.100.1", "root", "secret")
    assert b"obj.id" in data
    assert [call.args[0] for call in session.write.call_args_list] == [
        b"root\r\n", b"secret\r\n", b"su\r\n", b"shell\r\n", b"cat /mnt/jffs2/hw_boardinfo\r\n",
    ]
