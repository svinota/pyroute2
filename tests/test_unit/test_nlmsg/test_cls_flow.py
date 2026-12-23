import pytest

from pyroute2.netlink.rtnl.tcmsg import cls_flow
from pyroute2.netlink.rtnl.tcmsg.common import tc_flow_keys


def get_mask(**kwarg):
    return dict(cls_flow.get_parameters(kwarg)['attrs'])['TCA_FLOW_KEYS']


@pytest.mark.parametrize('key,mask', tc_flow_keys.items())
def test_single_key(key, mask):
    assert get_mask(mode='map', key=key) == mask
    assert get_mask(mode='hash', keys=key) == mask


@pytest.mark.parametrize(
    'keys,mask',
    (
        ('src,dst', 0x01 | 0x02),
        ('src, dst', 0x01 | 0x02),
        ('src,nfct-src', 0x01 | 0x0200),
        ('proto-src,nfct-proto-dst', 0x08 | 0x1000),
        (['src', 'proto-dst'], 0x01 | 0x10),
        (('src', 'proto-dst'), 0x01 | 0x10),
    ),
)
def test_multiple_keys(keys, mask):
    assert get_mask(mode='hash', keys=keys) == mask
