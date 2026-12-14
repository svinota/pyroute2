from ipaddress import IPv4Network

import pytest

from pyroute2.wirouting import RouteDoesNotExist, RouteExists, WiRoute

pytestmark = [pytest.mark.asyncio]


async def test_get_ipv4_routes_for():
    async for route in WiRoute().get_ipv4_routes_for("8.8.8.8/32"):
        assert route.dest == IPv4Network('8.8.8.8/32')
        link = await WiRoute().get_link_view(index=route.oif)
        assert route.oifname == link.name
        assert not route.is_default_route()
        assert route.rt_type_name == "unicast"


async def test_dump_routes():
    async for route in WiRoute().dump_routes(dst="127.0.0.1"):
        assert route.oifname == "lo"


async def test_get_route_view(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        await wiroute.route("add", dst="10.9.9.0/24", oif=1, scope="link")
        route = await wiroute.get_route_view(dst="10.9.9.0", dst_len=24)
        assert route.dst == IPv4Network("10.9.9.0/24")
        with pytest.raises(RouteDoesNotExist):
            await wiroute.get_route_view(dst="10.99.0.0")


async def test_temp_route(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        async with wiroute.temp_route(
            dst="10.9.9.0/24", oif=1, scope="link", table=200
        ) as route:
            assert route.dst == IPv4Network("10.9.9.0/24")
            assert route.table == 200
        assert not [r async for r in wiroute.dump_routes(dst="10.9.9.0")]


async def test_temp_route_exists(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        await wiroute.route("add", dst="10.9.9.0/24", oif=1, scope="link")
        with pytest.raises(RouteExists):
            async with wiroute.temp_route(
                dst="10.9.9.0/24", oif=1, scope="link"
            ):
                pass
        route = await wiroute.get_route_view(dst="10.9.9.0", dst_len=24)
        assert route.dst == IPv4Network("10.9.9.0/24")


async def test_temp_route_default(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        await wiroute.link("add", ifname="d0", kind="dummy", state="up")
        await wiroute.link("add", ifname="d1", kind="dummy", state="up")
        d0 = await wiroute.get_link_view(ifname="d0")
        d1 = await wiroute.get_link_view(ifname="d1")

        # a default route in another table must not be selected
        await wiroute.route(
            "add", dst="default", oif=d0.index, scope="link", table=200
        )
        async with wiroute.temp_route(
            dst="default", oif=d1.index, scope="link"
        ) as route:
            assert route.is_default_route()
            assert route.oif == d1.index
        assert not [r async for r in wiroute.dump_routes(dst_len=0, table=254)]


async def test_temp_route_blackhole(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        async with wiroute.temp_route(
            dst="9.8.7.7/32", type="blackhole"
        ) as route:
            assert route.oif is None
            assert route.rt_type_name == "blackhole"
        assert not [r async for r in wiroute.dump_routes(dst="9.8.7.7")]


async def test_temp_route_deleted_inside(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        async with wiroute.temp_route(
            dst="10.9.9.0/24", oif=1, scope="link"
        ) as route:
            await wiroute.route("del", route=route)
        assert not [r async for r in wiroute.dump_routes(dst="10.9.9.0")]


async def test_temp_route_keep_on_error(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        with pytest.raises(RuntimeError):
            async with wiroute.temp_route(
                dst="10.5.5.0/24", oif=1, scope="link"
            ):
                raise RuntimeError()
        assert [r async for r in wiroute.dump_routes(dst="10.5.5.0")]


async def test_temp_route_cleanup_on_error(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        with pytest.raises(RuntimeError):
            async with wiroute.temp_route(
                dst="10.5.5.0/24", oif=1, scope="link", keep_on_error=False
            ):
                raise RuntimeError()
        assert not [r async for r in wiroute.dump_routes(dst="10.5.5.0")]


async def test_temp_route_oif_link_view(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        await wiroute.link("add", ifname="d0", kind="dummy", state="up")
        link = await wiroute.get_link_view(ifname="d0")
        async with wiroute.temp_route(
            dst="10.9.9.0/24", oif=link, scope="link"
        ) as route:
            assert route.oif == link.index
        assert not [r async for r in wiroute.dump_routes(dst="10.9.9.0")]


async def test_temp_route_oif_name(nsname):
    async with WiRoute(netns=nsname) as wiroute:
        await wiroute.link("add", ifname="d0", kind="dummy", state="up")
        async with wiroute.temp_route(
            dst="10.9.9.0/24", oif="d0", scope="link"
        ) as route:
            assert route.oifname == "d0"
        assert not [r async for r in wiroute.dump_routes(dst="10.9.9.0")]
