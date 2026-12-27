import pytest

from pyroute2.netlink.rtnl.tcmsg import sched_fq_codel


@pytest.mark.parametrize(
    'params',
    (
        {'fqc_limit': 42, 'fqc_target': '5ms'},
        {'fq_codel_limit': 42, 'fq_codel_target': '5ms'},
        {'TCA_FQ_CODEL_LIMIT': 42, 'TCA_FQ_CODEL_TARGET': 5000},
    ),
)
def test_fq_codel_parameters(params, caplog):
    assert sched_fq_codel.get_parameters(params)['attrs'] == [
        ['TCA_FQ_CODEL_LIMIT', 42],
        ['TCA_FQ_CODEL_TARGET', 5000],
    ]
    assert not caplog.records


def test_fq_codel_explicit_attribute_takes_precedence():
    params = {'fqc_ecn': 1, 'fq_codel_ecn': 1, 'TCA_FQ_CODEL_ECN': 0}
    assert sched_fq_codel.get_parameters(params)['attrs'] == [
        ['TCA_FQ_CODEL_ECN', 0]
    ]
