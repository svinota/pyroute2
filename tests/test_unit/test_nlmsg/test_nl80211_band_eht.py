# SPDX-License-Identifier: Apache-2.0
#
# The band interface type data is addressed by position, so the EHT
# capabilities of a Wi-Fi 7 phy are only readable if
# NL80211_BAND_IFTYPE_ATTR_VENDOR_ELEMS and the four EHT attributes are
# declared at the right index. A missing entry in the middle does not raise:
# every attribute after it silently gets the name of its neighbour.
#
# See enum nl80211_band_iftype_attr in include/uapi/linux/nl80211.h.

import struct

import pytest

from pyroute2.netlink.nl80211 import nl80211cmd


def nla(atype, payload):
    length = 4 + len(payload)
    return struct.pack('=HH', length, atype) + payload + b'\0' * (-length % 4)


def band_with(iftype_data):
    """Build a band attribute holding one interface type data entry each."""
    entries = b''.join(nla(0, entry) for entry in iftype_data)
    return nla(0, nla(9, entries))  # 9 = NL80211_BAND_ATTR_IFTYPE_DATA


def decode_band(iftype_data):
    band = nl80211cmd.band(band_with(iftype_data), offset=0)
    band.decode()
    return band.get_attr('NL80211_BAND_ATTR_IFTYPE_DATA')


@pytest.mark.parametrize(
    'name,index',
    (
        ('NL80211_BAND_IFTYPE_ATTR_IFTYPES', 1),
        ('NL80211_BAND_IFTYPE_ATTR_HE_CAP_MAC', 2),
        ('NL80211_BAND_IFTYPE_ATTR_HE_CAP_PHY', 3),
        ('NL80211_BAND_IFTYPE_ATTR_HE_CAP_MCS_SET', 4),
        ('NL80211_BAND_IFTYPE_ATTR_HE_CAP_PPE', 5),
        ('NL80211_BAND_IFTYPE_ATTR_HE_6GHZ_CAPA', 6),
        ('NL80211_BAND_IFTYPE_ATTR_VENDOR_ELEMS', 7),
        ('NL80211_BAND_IFTYPE_ATTR_EHT_CAP_MAC', 8),
        ('NL80211_BAND_IFTYPE_ATTR_EHT_CAP_PHY', 9),
        ('NL80211_BAND_IFTYPE_ATTR_EHT_CAP_MCS_SET', 10),
        ('NL80211_BAND_IFTYPE_ATTR_EHT_CAP_PPE', 11),
        ('NL80211_BAND_IFTYPE_ATTR_UHR_CAP_MAC', 12),
        ('NL80211_BAND_IFTYPE_ATTR_UHR_CAP_PHY', 13),
    ),
)
def test_iftype_attr_index(name, index):
    names = [attr_name for attr_name, _ in nl80211cmd.band.iftype_data.nla_map]
    assert names.index(name) == index


def test_eht_capabilities():
    entry = (
        nla(2, b'\x11\x22\x33\x44\x55\x66')  # HE_CAP_MAC
        + nla(8, b'\x31\xa7')  # EHT_CAP_MAC
        + nla(9, bytes(range(9)))  # EHT_CAP_PHY
        + nla(10, b'\xaa' * 9)  # EHT_CAP_MCS_SET, 9 bytes up to 160 MHz
        + nla(11, b'\x00\x00\x00\x00\x00\x00')  # EHT_CAP_PPE
    )
    (iftype,) = decode_band([entry])

    assert iftype.get_attr('NL80211_BAND_IFTYPE_ATTR_HE_CAP_MAC') == (
        0x11,
        0x22,
        0x33,
        0x44,
        0x55,
        0x66,
    )
    assert iftype.get_attr('NL80211_BAND_IFTYPE_ATTR_EHT_CAP_MAC') == (
        0x31,
        0xA7,
    )
    assert iftype.get_attr('NL80211_BAND_IFTYPE_ATTR_EHT_CAP_PHY') == tuple(
        range(9)
    )
    assert (
        iftype.get_attr('NL80211_BAND_IFTYPE_ATTR_EHT_CAP_MCS_SET')
        == (0xAA,) * 9
    )
    assert iftype.get_attr('NL80211_BAND_IFTYPE_ATTR_EHT_CAP_PPE') == (0,) * 6


def test_eht_mcs_set_320mhz_is_not_truncated():
    """The 320 MHz variant is 12 bytes long, a fixed struct would cut it."""
    entry = nla(8, b'\x31\xa7') + nla(10, bytes(range(12)))
    (iftype,) = decode_band([entry])

    assert iftype.get_attr(
        'NL80211_BAND_IFTYPE_ATTR_EHT_CAP_MCS_SET'
    ) == tuple(range(12))


def test_wifi6_band_has_no_eht_capabilities():
    """A Wi-Fi 6 phy reports HE only: the EHT names must resolve to None."""
    (iftype,) = decode_band([nla(2, b'\x11\x22\x33\x44\x55\x66')])

    assert iftype.get_attr('NL80211_BAND_IFTYPE_ATTR_HE_CAP_MAC') == (
        0x11,
        0x22,
        0x33,
        0x44,
        0x55,
        0x66,
    )
    assert iftype.get_attr('NL80211_BAND_IFTYPE_ATTR_EHT_CAP_MAC') is None


def test_uhr_capabilities():
    """The next generation reports them after the EHT ones, same shape."""
    (iftype,) = decode_band(
        [nla(12, b'\x00\x01') + nla(13, bytes(range(9)))]  # MAC then PHY
    )

    assert iftype.get_attr('NL80211_BAND_IFTYPE_ATTR_UHR_CAP_MAC') == (0, 1)
    assert iftype.get_attr('NL80211_BAND_IFTYPE_ATTR_UHR_CAP_PHY') == tuple(
        range(9)
    )
