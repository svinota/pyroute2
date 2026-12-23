import pytest
from pr2test.context_manager import make_test_matrix, skip_if_not_supported
from pr2test.marks import require_root

pytestmark = [require_root()]
test_matrix = make_test_matrix(targets=['local', 'netns'])


@pytest.mark.parametrize(
    'spec,expected',
    (
        ({'mode': 'map', 'key': 'proto-src'}, {'proto-src'}),
        ({'mode': 'hash', 'keys': 'nfct-src'}, {'nfct-src'}),
        ({'mode': 'hash', 'keys': 'src,nfct-src'}, {'src', 'nfct-src'}),
    ),
    ids=('map', 'hash-single', 'hash-multi'),
)
@pytest.mark.parametrize('context', test_matrix, indirect=True)
@skip_if_not_supported
def test_flow_keys(context, spec, expected):
    index, ifname = context.default_interface
    context.ipr.tc('add', 'htb', index=index, handle='1:', default='20:0')
    context.ipr.tc(
        'add-filter',
        'flow',
        index=index,
        parent='1:0',
        handle=1,
        divisor=1024,
        baseclass=0x10010,
        **spec,
    )
    keys = [
        x.get(('TCA_OPTIONS', 'TCA_FLOW_KEYS', 'flow_keys'))
        for x in context.ipr.get_filters(index=index, parent=0x10000)
        if x.get(('TCA_OPTIONS', 'TCA_FLOW_KEYS'))
    ]
    assert len(keys) == 1
    assert set(keys[0].split(',')) == expected
