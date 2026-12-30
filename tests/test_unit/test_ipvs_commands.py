import asyncio

import pytest

from pyroute2 import IPVSDest, IPVSService
from pyroute2.ipvs import AsyncIPVS
from pyroute2.netlink.generic import ipvs


class FakeSocket:
    async def _do_request(self, msg, msg_flags):
        return msg['cmd']


service = IPVSService(addr='10.0.0.1', port=80, protocol=6)
dest = IPVSDest(addr='10.0.0.2', port=80)


@pytest.mark.parametrize('command', ('set', 'update'))
@pytest.mark.parametrize(
    'method,args,expected',
    (
        (AsyncIPVS.service, (service,), ipvs.IPVS_CMD_SET_SERVICE),
        (AsyncIPVS.dest, (service, dest), ipvs.IPVS_CMD_SET_DEST),
    ),
    ids=('service', 'dest'),
)
def test_modify_commands(command, method, args, expected):
    assert asyncio.run(method(FakeSocket(), command, *args)) == expected
