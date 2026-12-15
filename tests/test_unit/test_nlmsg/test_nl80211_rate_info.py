# SPDX-License-Identifier: Apache-2.0
#
# The rate information of a station ends with the UHR entries: the MCS index
# and two flags. The map must declare them, or they decode as anonymous
# attributes.
#
# See enum nl80211_rate_info in include/uapi/linux/nl80211.h.

import struct

import pytest

from pyroute2.netlink.nl80211 import nl80211cmd


def nla(atype, payload=b''):
    length = 4 + len(payload)
    return struct.pack('=HH', length, atype) + payload + b'\0' * (-length % 4)


def decode_rate_info(attrs):
    """The rate information of a station, as STA_INFO_RX_BITRATE holds it."""
    rate_info = nl80211cmd.STAInfo.rate_info(nla(0, attrs), offset=0)
    rate_info.decode()
    return rate_info


@pytest.mark.parametrize(
    'name,index',
    (
        ('NL80211_RATE_INFO_16_MHZ_WIDTH', 29),
        ('NL80211_RATE_INFO_UHR_MCS', 30),
        ('NL80211_RATE_INFO_UHR_ELR', 31),
        ('NL80211_RATE_INFO_UHR_IM', 32),
    ),
)
def test_rate_info_attr_index(name, index):
    names = [
        attr_name for attr_name, _ in nl80211cmd.STAInfo.rate_info.nla_map
    ]
    assert names.index(name) == index


def test_uhr_rate():
    rate_info = decode_rate_info(
        nla(30, struct.pack('=B', 13))  # UHR_MCS
        + nla(31)  # UHR_ELR, a flag carries no payload
        + nla(32)  # UHR_IM
    )

    assert rate_info.get_attr('NL80211_RATE_INFO_UHR_MCS') == 13
    assert rate_info.get_attr('NL80211_RATE_INFO_UHR_ELR') is True
    assert rate_info.get_attr('NL80211_RATE_INFO_UHR_IM') is True
