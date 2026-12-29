import pytest

from pyroute2 import IPVSDest, IPVSService
from pyroute2.netlink.generic import ipvs


def roundtrip(kind, record):
    name = f'IPVS_CMD_ATTR_{kind}'
    msg = ipvs.ipvsmsg()
    msg['attrs'] = [(name, record.dump_nla())]
    msg.encode()
    decoded = ipvs.ipvsmsg(msg.data)
    decoded.decode()
    return decoded


@pytest.mark.parametrize(
    'cls,kind,spec',
    (
        (
            IPVSService,
            'SERVICE',
            {'protocol': 6, 'sched_name': 'rr', 'timeout': 30},
        ),
        (
            IPVSDest,
            'DEST',
            {'fwd_method': 0, 'weight': 5, 'u_thresh': 7, 'l_thresh': 3},
        ),
    ),
    ids=('service', 'dest'),
)
def test_from_message_values(cls, kind, spec):
    record = cls(addr='10.0.0.1', port=80, **spec)
    result = cls.from_message(roundtrip(kind, record))
    for key, value in spec.items():
        assert result[key] == value


def test_from_message_netmask():
    service = IPVSService(
        addr='10.0.0.1', port=80, protocol=6, netmask='255.255.255.0'
    )
    result = IPVSService.from_message(roundtrip('SERVICE', service))
    assert result['netmask'] == '255.255.255.0'


def test_from_message_modify():
    dest = IPVSDest(addr='10.0.0.1', port=80, fwd_method=0, weight=5)
    result = IPVSDest.from_message(roundtrip('DEST', dest))
    result['weight'] = 50
    sent = roundtrip('DEST', result).get_attr('IPVS_CMD_ATTR_DEST')
    assert sent.get_attrs('IPVS_DEST_ATTR_WEIGHT') == [50]
    assert sent.get_attrs('IPVS_DEST_ATTR_FWD_METHOD') == [0]
