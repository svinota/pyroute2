# SPDX-License-Identifier: Apache-2.0
#
# The 6 GHz and EHT entries of the channel list decide whether a phy can run
# Wi-Fi 7 on a given channel: a channel that carries NO_EHT or NO_320MHZ
# cannot, and PSD is the transmit power limit of the 6 GHz low power mode.
# They are addressed by position, see enum nl80211_frequency_attr in
# include/uapi/linux/nl80211.h.

import struct

import pytest

from pyroute2.netlink.nl80211 import nl80211cmd


def nla(atype, payload=b''):
    length = 4 + len(payload)
    return struct.pack('=HH', length, atype) + payload + b'\0' * (-length % 4)


def decode_frequency(attrs):
    frequency = nl80211cmd.band.frequency(nla(0, attrs), offset=0)
    frequency.decode()
    return frequency


@pytest.mark.parametrize(
    'name,index',
    (
        ('NL80211_FREQUENCY_ATTR_16MHZ', 25),
        ('NL80211_FREQUENCY_ATTR_NO_320MHZ', 26),
        ('NL80211_FREQUENCY_ATTR_NO_EHT', 27),
        ('NL80211_FREQUENCY_ATTR_PSD', 28),
        ('NL80211_FREQUENCY_ATTR_DFS_CONCURRENT', 29),
        ('NL80211_FREQUENCY_ATTR_NO_6GHZ_VLP_CLIENT', 30),
        ('NL80211_FREQUENCY_ATTR_NO_6GHZ_AFC_CLIENT', 31),
        ('NL80211_FREQUENCY_ATTR_CAN_MONITOR', 32),
        ('NL80211_FREQUENCY_ATTR_ALLOW_6GHZ_VLP_AP', 33),
        ('NL80211_FREQUENCY_ATTR_ALLOW_20MHZ_ACTIVITY', 34),
        ('NL80211_FREQUENCY_ATTR_NO_4MHZ', 35),
        ('NL80211_FREQUENCY_ATTR_NO_8MHZ', 36),
        ('NL80211_FREQUENCY_ATTR_NO_16MHZ', 37),
        ('NL80211_FREQUENCY_ATTR_S1G_NO_PRIMARY', 38),
        ('NL80211_FREQUENCY_ATTR_NO_UHR', 39),
        ('NL80211_FREQUENCY_ATTR_CAC_START_TIME', 40),
        ('NL80211_FREQUENCY_ATTR_PAD', 41),
    ),
)
def test_frequency_attr_index(name, index):
    names = [attr_name for attr_name, _ in nl80211cmd.band.frequency.nla_map]
    assert names.index(name) == index


def test_6ghz_channel_capabilities():
    """A 6 GHz Wi-Fi 7 channel, as nl80211_msg_put_channel emits it."""
    frequency = decode_frequency(
        nla(1, struct.pack('=I', 5955))  # FREQ
        + nla(28, struct.pack('=b', -2))  # PSD, signed dBm
        + nla(33)  # ALLOW_6GHZ_VLP_AP, a flag carries no payload
        + nla(6, struct.pack('=I', 60000))  # MAX_TX_POWER, in mBm
    )

    assert frequency.get_attr('NL80211_FREQUENCY_ATTR_FREQ') == 5955
    assert frequency.get_attr('NL80211_FREQUENCY_ATTR_PSD') == -2
    assert (
        frequency.get_attr('NL80211_FREQUENCY_ATTR_ALLOW_6GHZ_VLP_AP') is True
    )
    assert frequency.get_attr('NL80211_FREQUENCY_ATTR_NO_EHT') is None


def test_channel_without_eht():
    frequency = decode_frequency(
        nla(1, struct.pack('=I', 5180))
        + nla(26)
        + nla(27)  # NO_320MHZ, NO_EHT
    )

    assert frequency.get_attr('NL80211_FREQUENCY_ATTR_NO_320MHZ') is True
    assert frequency.get_attr('NL80211_FREQUENCY_ATTR_NO_EHT') is True


def test_cac_start_time_is_aligned_by_a_pad():
    """nla_put_u64_64bit pads the 64-bit value with an empty attribute."""
    frequency = decode_frequency(
        nla(1, struct.pack('=I', 5500))
        + nla(41)  # PAD, empty
        + nla(40, struct.pack('=Q', 1234567890))  # CAC_START_TIME
    )

    assert (
        frequency.get_attr('NL80211_FREQUENCY_ATTR_CAC_START_TIME')
        == 1234567890
    )
    assert frequency.get_attr('NL80211_FREQUENCY_ATTR_PAD') == ''
