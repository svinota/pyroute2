from pyroute2.protocols import ip6msg


def test_ip6msg_encode_decode():
    msg = ip6msg()
    msg['plen'] = 0x1234
    msg['next_header'] = 59
    msg['hop_limit'] = 64
    msg['src'] = '2001:db8::1'
    msg['dst'] = '2001:db8::2'
    msg.encode()

    # plen is in network byte order (be16)
    assert msg.buf[4:6] == b'\x12\x34'
    assert len(msg.buf) == 40

    decoded = ip6msg(buf=msg.buf)
    decoded.decode()
    assert decoded['version'] == 6 << 4
    assert decoded['plen'] == 0x1234
    assert decoded['next_header'] == 59
    assert decoded['hop_limit'] == 64
    assert decoded['src'] == '2001:db8::1'
    assert decoded['dst'] == '2001:db8::2'
