import time

import pytest

from pyroute2 import AsyncIPRoute, config, netns
from pyroute2.common import uifname


def fake_create(*argv, **kwarg):
    time.sleep(600)


@pytest.mark.asyncio
async def test_netns_timeout(monkeypatch):
    monkeypatch.setattr(config, 'default_create_socket_timeout', 1)
    monkeypatch.setattr(config, 'default_communicate_timeout', 0.3)
    monkeypatch.setattr(netns, '_create_socket_child', fake_create)

    ipr = AsyncIPRoute(netns=uifname())
    ts_start = time.time()
    with pytest.raises(TimeoutError):
        await ipr.setup_endpoint()
    assert time.time() - ts_start < 2


@pytest.mark.asyncio
async def test_close_on_setsockopt_error(monkeypatch):
    sockets = []
    create_socket = netns.create_socket

    def create_and_track(*argv, **kwarg):
        sockets.append(create_socket(*argv, **kwarg))
        return sockets[-1]

    monkeypatch.setattr(netns, 'create_socket', create_and_track)

    # setsockopt() expects an integer
    ipr = AsyncIPRoute(sndbuf='invalid')
    with pytest.raises(TypeError):
        await ipr.setup_endpoint()
    assert len(sockets) == 1
    assert sockets[0].fileno() == -1
