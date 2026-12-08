import struct

import pytest

from pyroute2.netlink.rtnl.ifinfmsg import ifinfmsg

IFLA_ADDRESS = 1
IFLA_MTU = 4


def nla(nla_type, payload):
    data = struct.pack('HH', 4 + len(payload), nla_type) + payload
    return data + b'\0' * (-len(data) % 4)


def link_message(address):
    # ifinfmsg header, IFLA_ADDRESS of the given length, then IFLA_MTU
    body = struct.pack('BxHiII', 0, 0, 5, 0, 0)
    body += nla(IFLA_ADDRESS, address) + nla(IFLA_MTU, struct.pack('I', 1476))
    return bytearray(struct.pack('IHHII', 16 + len(body), 16, 0, 0, 0) + body)


@pytest.mark.parametrize(
    'address,expected',
    (
        (bytes([0x52, 0x54, 0, 0x12, 0x34, 0x56]), '52:54:00:12:34:56'),
        # ipip, gre, sit: the local IPv4 address
        (bytes([10, 0, 0, 1]), '0a:00:00:01'),
        # ip6gre: the local IPv6 address
        (bytes(range(16)), ':'.join('%02x' % i for i in range(16))),
        # IPoIB
        (bytes(range(20)), ':'.join('%02x' % i for i in range(20))),
    ),
    ids=('mac', 'ipv4', 'ipv6', 'ipoib'),
)
def test_l2addr_decode_length(address, expected):
    msg = ifinfmsg(link_message(address))
    msg.decode()
    assert msg.get_attr('IFLA_ADDRESS') == expected
    assert msg.get_attr('IFLA_MTU') == 1476


def test_l2addr_encode():
    msg = ifinfmsg()
    msg['attrs'] = [('IFLA_ADDRESS', '52:54:0:12:34:56')]
    msg.encode()
    assert msg.data[-12:] == nla(
        IFLA_ADDRESS, bytes([0x52, 0x54, 0, 0x12, 0x34, 0x56])
    )
