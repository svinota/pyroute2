# SPDX-License-Identifier: Apache-2.0
#
# The sub 1 GHz capabilities are opaque blobs, whose size depends on the band,
# so the map declares them as plain byte arrays. A missing entry does not fail:
# it decodes as an anonymous attribute.
#
# See enum nl80211_band_attr in include/uapi/linux/nl80211.h.

import struct

import pytest

from pyroute2.netlink.nl80211 import nl80211cmd


def nla(atype, payload=b''):
    length = 4 + len(payload)
    return struct.pack('=HH', length, atype) + payload + b'\0' * (-length % 4)


def decode_band(attrs):
    band = nl80211cmd.band(nla(0, attrs), offset=0)
    band.decode()
    return band


@pytest.mark.parametrize(
    'name,index',
    (
        ('NL80211_BAND_ATTR_IFTYPE_DATA', 9),
        ('NL80211_BAND_ATTR_EDMG_CHANNELS', 10),
        ('NL80211_BAND_ATTR_EDMG_BW_CONFIG', 11),
        ('NL80211_BAND_ATTR_S1G_MCS_NSS_SET', 12),
        ('NL80211_BAND_ATTR_S1G_CAPA', 13),
    ),
)
def test_band_attr_index(name, index):
    names = [attr_name for attr_name, _ in nl80211cmd.band.nla_map]
    assert names.index(name) == index


def test_s1g_capabilities():
    band = decode_band(
        nla(12, bytes(range(5))) + nla(13, bytes(range(10)))  # NSS/MCS, CAPA
    )

    assert band.get_attr('NL80211_BAND_ATTR_S1G_MCS_NSS_SET') == tuple(
        range(5)
    )
    assert band.get_attr('NL80211_BAND_ATTR_S1G_CAPA') == tuple(range(10))
