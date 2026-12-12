import asyncio
import json
import socket
import struct

import pytest

from pyroute2.plan9 import Marshal9P, Plan9Exit, Rerror
from pyroute2.plan9.server import Plan9ServerSocket


def rerror(ename, tag=1):
    data = ename.encode('utf-8')
    body = struct.pack('=H', len(data)) + data
    return struct.pack('=IBH', 7 + len(body), Rerror, tag) + body


def raised_by(ename):
    with pytest.raises(BaseException) as e:
        list(Marshal9P().parse(rerror(ename)))
    return e.value


@pytest.mark.parametrize(
    'spec,cls,args',
    (
        ({'class': 'KeyError', 'argv': [], 'str': 'k'}, KeyError, ('k',)),
        (
            {'class': 'FileNotFoundError', 'argv': [2, 'No such file']},
            FileNotFoundError,
            (2, 'No such file'),
        ),
        (
            {'class': 'Plan9Exit', 'argv': [], 'str': 'bye'},
            Plan9Exit,
            ('bye',),
        ),
        ({'class': 'NoSuchClass', 'argv': ['x']}, Exception, ('x',)),
    ),
)
def test_rerror_known_classes(spec, cls, args):
    e = raised_by(json.dumps(spec))
    assert type(e) is cls
    assert e.args == args


@pytest.mark.parametrize(
    'name', ('exec', 'eval', 'open', 'print', 'type', 'SystemExit')
)
def test_rerror_class_must_be_an_exception(name, tmp_path):
    marker = tmp_path / 'marker'
    code = f'open({str(marker)!r}, "w").write("x")'
    e = raised_by(json.dumps({'class': name, 'argv': [code], 'str': ''}))
    assert type(e) is Exception
    assert e.args == (code,)
    assert not marker.exists()


@pytest.mark.parametrize(
    'ename', ('permission denied', '[1, 2]', '"text"', '{"class": 1}')
)
def test_rerror_non_spec_ename(ename):
    e = raised_by(ename)
    assert type(e) is Exception


@pytest.mark.asyncio
async def test_server_ignores_rerror_class_from_client(tmp_path):
    marker = tmp_path / 'marker'
    server_sock, client_sock = socket.socketpair()
    server = Plan9ServerSocket(use_socket=server_sock)
    await server.async_run()
    code = f'open({str(marker)!r}, "w").write("x")'
    payload = json.dumps({'class': 'exec', 'argv': [code], 'str': ''})
    client_sock.sendall(rerror(payload))
    await asyncio.sleep(0.2)
    client_sock.close()
    server.close()
    assert not marker.exists()
