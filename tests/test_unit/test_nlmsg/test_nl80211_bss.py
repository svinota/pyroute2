# SPDX-License-Identifier: Apache-2.0
#
# The tail of the BSS attributes carries the MLO link and the 6 GHz data of a
# scan result, up to the MAX sentinel. Every entry needs to be declared: a
# missing one does not fail, it decodes as an anonymous attribute.
#
# See enum nl80211_bss in include/uapi/linux/nl80211.h.

import struct

import pytest

from pyroute2.netlink.nl80211 import nl80211cmd


def nla(atype, payload=b''):
    length = 4 + len(payload)
    return struct.pack('=HH', length, atype) + payload + b'\0' * (-length % 4)


def decode_bss(attrs):
    bss = nl80211cmd.bss(nla(0, attrs), offset=0)
    bss.decode()
    return bss


@pytest.mark.parametrize(
    'name,index',
    (
        ('NL80211_BSS_PRESP_DATA', 14),
        ('NL80211_BSS_LAST_SEEN_BOOTTIME', 15),
        ('NL80211_BSS_PAD', 16),
        ('NL80211_BSS_PARENT_TSF', 17),
        ('NL80211_BSS_PARENT_BSSID', 18),
        ('NL80211_BSS_CHAIN_SIGNAL', 19),
        ('NL80211_BSS_FREQUENCY_OFFSET', 20),
        ('NL80211_BSS_MLO_LINK_ID', 21),
        ('NL80211_BSS_MLD_ADDR', 22),
        ('NL80211_BSS_USE_FOR', 23),
        ('NL80211_BSS_CANNOT_USE_REASONS', 24),
        ('NL80211_BSS_MAX', 25),
    ),
)
def test_bss_attr_index(name, index):
    names = [attr_name for attr_name, _ in nl80211cmd.bss.nla_map]
    assert names.index(name) == index


def test_last_seen_boottime():
    """The u64 timestamp and the padding attribute that aligns it."""
    bss = decode_bss(
        nla(15, struct.pack('=Q', 658909659884)) + nla(16)  # PAD, empty
    )

    assert bss.get_attr('NL80211_BSS_LAST_SEEN_BOOTTIME') == 658909659884
    assert bss.get_attr('NL80211_BSS_PAD') == ''


def test_mlo_link():
    bss = decode_bss(
        nla(21, struct.pack('=B', 2))
        + nla(22, bytes.fromhex('001122334455'))  # MLD_ADDR
        + nla(23, struct.pack('=I', 3))  # USE_FOR
    )

    assert bss.get_attr('NL80211_BSS_MLO_LINK_ID') == 2
    assert bss.get_attr('NL80211_BSS_MLD_ADDR') == '00:11:22:33:44:55'
    assert bss.get_attr('NL80211_BSS_USE_FOR') == 3


def test_chain_signal():
    """A nested array of signed dBm, one per antenna."""
    bss = decode_bss(nla(19, nla(0, b'\xe1') + nla(1, b'\xca')))

    assert bss.get_attr('NL80211_BSS_CHAIN_SIGNAL') == [-31, -54]
