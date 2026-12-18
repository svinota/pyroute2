from pyroute2.protocols import ip6msg


def test_ip6msg_encode_decode():
    msg = ip6msg()
    msg['ver'] = 6
    msg['prio'] = 0
    msg['flow'] = 0
    msg['plen'] = 0x1234
    msg['nh'] = 59
    msg['hlim'] = 64
    msg['src'] = '2001:db8::1'
    msg['dst'] = '2001:db8::2'
    msg.encode()

    # plen is in network byte order (be16)
    assert msg.buf[4:6] == b'\x12\x34'
    assert len(msg.buf) == 40

    decoded = ip6msg(buf=msg.buf)
    decoded.decode()
    assert decoded['ver'] == 6
    assert decoded['plen'] == 0x1234
    assert decoded['nh'] == 59
    assert decoded['hlim'] == 64
    assert decoded['src'] == '2001:db8::1'
    assert decoded['dst'] == '2001:db8::2'
