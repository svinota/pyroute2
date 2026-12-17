# Decoding of a real split wiphy dump: the interface type data carrying the HE
# capabilities, and the 6 GHz channels with their regulatory flags.
#
# It pins what the non-split dump cannot show: the kernel only sends the
# interface type data, the 6 GHz band and the per channel width flags when the
# request carries NL80211_ATTR_SPLIT_WIPHY_DUMP.

from pathlib import Path

import pytest

from pyroute2.common import load_dump
from pyroute2.iwutil import BANDS_ATTR, FREQS_ATTR, merge_wiphy_parts
from pyroute2.netlink.nl80211 import NL80211_NAMES, MarshalNl80211, nl80211cmd

SAMPLE = 'test_unit/test_nlmsg/iw_phy_6ghz_split.dump'


def messages():
    """The three messages of the sample."""
    with Path(SAMPLE).open('r', encoding='utf-8') as fp:
        data = load_dump(fp)
    parsed = list(MarshalNl80211().parse(data))
    assert len(parsed) == 3
    return parsed


@pytest.fixture
def bands():
    """All the bands of the three messages of the sample."""
    return [
        band
        for message in messages()
        for band in message.get_attr('NL80211_ATTR_WIPHY_BANDS') or []
    ]


def test_interface_type_data_carries_he_capabilities(bands):
    """The 6 GHz band announces HE, and no EHT: it is a Wi-Fi 6E card."""
    iftype_data = [
        entry
        for band in bands
        for entry in band.get_attr('NL80211_BAND_ATTR_IFTYPE_DATA') or []
    ]

    assert iftype_data
    for entry in iftype_data:
        assert entry.get_attr('NL80211_BAND_IFTYPE_ATTR_HE_CAP_MAC')
        assert entry.get_attr('NL80211_BAND_IFTYPE_ATTR_EHT_CAP_MAC') is None


def test_6ghz_channels(bands):
    freqs = [
        chan.get_attr('NL80211_FREQUENCY_ATTR_FREQ')
        for band in bands
        for chan in band.get_attr('NL80211_BAND_ATTR_FREQS') or []
    ]

    assert freqs == [5955, 5975]


def test_6ghz_channel_flags(bands):
    chan = next(
        chan
        for band in bands
        for chan in band.get_attr('NL80211_BAND_ATTR_FREQS') or []
        if chan.get_attr('NL80211_FREQUENCY_ATTR_FREQ') == 5955
    )

    assert chan.get_attr('NL80211_FREQUENCY_ATTR_MAX_TX_POWER') == 2200
    assert chan.get_attr('NL80211_FREQUENCY_ATTR_NO_IR') is True
    assert chan.get_attr('NL80211_FREQUENCY_ATTR_INDOOR_ONLY') is True
    assert chan.get_attr('NL80211_FREQUENCY_ATTR_NO_320MHZ') is True
    assert chan.get_attr('NL80211_FREQUENCY_ATTR_NO_6GHZ_VLP_CLIENT') is True
    assert chan.get_attr('NL80211_FREQUENCY_ATTR_NO_6GHZ_AFC_CLIENT') is True


def test_no_eht_is_a_regulatory_flag_not_a_phy_capability(bands):
    """A channel keeps NO_EHT unset even on a phy without EHT.

    So the Wi-Fi 7 support of a phy has to be read from the interface type
    data, never from the channel flags.
    """
    for band in bands:
        for chan in band.get_attr('NL80211_BAND_ATTR_FREQS') or []:
            assert chan.get_attr('NL80211_FREQUENCY_ATTR_NO_EHT') is None


def make_band(static, freqs):
    """One band element, as the kernel nests it in NL80211_ATTR_WIPHY_BANDS."""
    band = nl80211cmd.band()
    band['attrs'] = []
    if static:
        band['attrs'].append(['NL80211_BAND_ATTR_RATES', []])
    band['attrs'].append([FREQS_ATTR, list(freqs)])
    return band


def make_part(index, bands):
    """One message of a split dump: a phy index and its bands."""
    part = nl80211cmd()
    part['cmd'] = NL80211_NAMES['NL80211_CMD_NEW_WIPHY']
    part['attrs'] = [['NL80211_ATTR_WIPHY', index], [BANDS_ATTR, bands]]
    return part


def test_split_wiphy_dump_is_a_flag():
    """NL80211_ATTR_SPLIT_WIPHY_DUMP is a presence flag, not a payload."""
    assert ('NL80211_ATTR_SPLIT_WIPHY_DUMP', 'flag') in nl80211cmd.nla_map


def test_merge_follows_the_band_starts():
    parts = [
        make_part(0, [make_band(static=True, freqs=[])]),
        make_part(0, [make_band(static=False, freqs=[2412])]),
        make_part(0, [make_band(static=False, freqs=[2417])]),
        make_part(0, [make_band(static=True, freqs=[])]),
        make_part(0, [make_band(static=False, freqs=[5180])]),
    ]

    (merged,) = merge_wiphy_parts(parts)

    bands = merged.get_attr(BANDS_ATTR)
    assert [band.get_attr(FREQS_ATTR) for band in bands] == [
        [2412, 2417],
        [5180],
    ]
    assert bands[0].get_attr('NL80211_BAND_ATTR_RATES') == []


def test_merge_splits_by_phy():
    parts = [
        make_part(7, [make_band(static=True, freqs=[])]),
        make_part(7, [make_band(static=False, freqs=[2412])]),
        make_part(8, [make_band(static=True, freqs=[])]),
        make_part(8, [make_band(static=False, freqs=[5180])]),
    ]

    first, second = merge_wiphy_parts(parts)

    assert first.get_attr('NL80211_ATTR_WIPHY') == 7
    assert first.get_attr(BANDS_ATTR)[0].get_attr(FREQS_ATTR) == [2412]
    assert second.get_attr('NL80211_ATTR_WIPHY') == 8
    assert second.get_attr(BANDS_ATTR)[0].get_attr(FREQS_ATTR) == [5180]


def test_merge_keeps_a_whole_dump_intact():
    """A non-split dump holds whole bands: merging must not split them."""
    (merged,) = merge_wiphy_parts(
        [make_part(0, [make_band(True, [2412]), make_band(True, [5180])])]
    )

    bands = merged.get_attr(BANDS_ATTR)
    assert [band.get_attr(FREQS_ATTR) for band in bands] == [[2412], [5180]]


def test_merge_on_the_real_dump():
    """The three messages of the sample describe one phy and one band."""
    (merged,) = merge_wiphy_parts(messages())

    assert merged.get_attr('NL80211_ATTR_WIPHY_NAME') == 'phy0'
    (band,) = merged.get_attr(BANDS_ATTR)
    assert [
        chan.get_attr('NL80211_FREQUENCY_ATTR_FREQ')
        for chan in band.get_attr(FREQS_ATTR)
    ] == [5955, 5975]
    assert band.get_attr('NL80211_BAND_ATTR_IFTYPE_DATA')
