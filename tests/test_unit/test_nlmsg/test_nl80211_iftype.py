# SPDX-License-Identifier: Apache-2.0
#
# enum nl80211_iftype is decoded twice, as the interface type flags of the band
# data and as those of an interface combination. Both maps must run to the end
# of the enum, NAN data interface and PD device included: a map that stops at
# NAN decodes the last two types as anonymous attributes.
#
# See enum nl80211_iftype in include/uapi/linux/nl80211.h.

import struct

import pytest

from pyroute2.netlink.nl80211 import nl80211cmd

NAN_DATA = 13
PD = 14


def nla(atype, payload=b''):
    length = 4 + len(payload)
    return struct.pack('=HH', length, atype) + payload + b'\0' * (-length % 4)


def decode_iftype_data(attrs):
    """The interface type data of a band, holding the IFTYPES flags."""
    entry = nla(0, attrs)
    band = nl80211cmd.band(nla(0, nla(9, entry)), offset=0)
    band.decode()
    (iftype_data,) = band.get_attr('NL80211_BAND_ATTR_IFTYPE_DATA')
    return iftype_data


@pytest.mark.parametrize(
    'name,index',
    (
        ('NL80211_IFTYPE_NAN', 12),
        ('NL80211_IFTYPE_NAN_DATA', NAN_DATA),
        ('NL80211_IFTYPE_PD', PD),
    ),
)
def test_iftype_attr_index(name, index):
    names = [
        attr_name
        for attr_name, _ in nl80211cmd.band.iftype_data.iftype.nla_map
    ]
    assert names.index(name) == index


def test_both_maps_follow_the_same_enum():
    band = nl80211cmd.band.iftype_data.iftype.nla_map
    combination = nl80211cmd.iface_combination.iface_limit.iftype.nla_map
    assert [name for name, _ in band] == [name for name, _ in combination]


def test_nan_data_and_pd_flags():
    iftype_data = decode_iftype_data(
        nla(1, nla(NAN_DATA) + nla(PD))  # IFTYPES carrying both flags
    )

    iftypes = dict(
        iftype_data.get_attr('NL80211_BAND_IFTYPE_ATTR_IFTYPES')['attrs']
    )
    assert iftypes['NL80211_IFTYPE_NAN_DATA'] is True
    assert iftypes['NL80211_IFTYPE_PD'] is True
    assert 'NL80211_IFTYPE_STATION' not in iftypes
