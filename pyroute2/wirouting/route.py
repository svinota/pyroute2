"""ip-route part of WiRoute()"""

import errno
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from functools import cached_property
from ipaddress import (
    IPv4Address,
    IPv4Network,
    IPv6Address,
    IPv6Network,
    ip_address,
    ip_network,
)
from socket import AF_INET, AF_INET6

from pyroute2.iproute.linux import AsyncIPRoute
from pyroute2.netlink.rt_files import RtProtosFile, RtScopesFile, RtTablesFile
from pyroute2.netlink.rtnl import rt_type
from pyroute2.wirouting.exception import RouteDoesNotExist
from pyroute2.wirouting.tools import Cacheable, temp_object

DEFAULT_DST = (None, "", "default", "0", "0.0.0.0", "0.0.0.0/0", "::", "::/0")
RT_TABLE_MAIN = 254


def route_family(params) -> int:
    """Return the family used by route("add", **params)"""
    if (family := params.get("family")) is not None:
        return family
    if (dst := params.get("dst")) in DEFAULT_DST:
        return AF_INET6 if dst in ("::", "::/0") else AF_INET
    network = ip_network(dst, strict=False)
    return AF_INET6 if network.version == 6 else AF_INET


def route_matches(params) -> dict:
    """Build the dump matches that identify a route created from params

    A route added without an explicit table lands in the main table, so
    restrict the matches to it: without a table the kernel also returns
    the default route of every other table.
    """
    matches = {
        key: params[key]
        for key in (
            "family",
            "table",
            "priority",
            "type",
            "scope",
            "proto",
            "tos",
        )
        if key in params
    }
    matches["family"] = route_family(params)
    matches.setdefault("table", RT_TABLE_MAIN)
    if (dst := params.get("dst")) in DEFAULT_DST:
        matches["dst_len"] = 0
        return matches
    network = ip_network(dst, strict=False)
    matches["dst_len"] = network.prefixlen
    if network.prefixlen:
        matches["dst"] = str(network.network_address)
    return matches


class RouteView(Cacheable):

    def __init__(self, nlmsg):
        self.nlmsg = nlmsg
        self.oifname: str | None = None
        super().__init__()

    def update_link_nlmsg(self, nlmsg):
        self.oifname = nlmsg.get_attr("IFLA_IFNAME")

    async def update(self, wiroute) -> "RouteView":
        """Clear cache and update nlmsg"""
        self.clear_cache()
        self.nlmsg = (
            await wiroute.route("get", dst=str(self.dst), family=self.family)
        )[0]
        link_nlmsg = (await wiroute.link("get", index=self.oif))[0]
        self.update_link_nlmsg(link_nlmsg)
        return self

    @property
    def family(self) -> int:
        return self.nlmsg["family"]

    @property
    def table(self) -> int:
        return self.nlmsg.get_attr('RTA_TABLE')

    @cached_property
    def table_name(self) -> str:
        return RtTablesFile().get_rt_name(self.table)

    @property
    def rt_type(self) -> int:
        return self.nlmsg['type']

    @cached_property
    def rt_type_name(self) -> str:
        return rt_type[self.rt_type]

    @cached_property
    def dest(self) -> IPv4Network | IPv6Network | None:
        if (ip := self.nlmsg.get_attr("RTA_DST")) is None:
            return None
        mask = self.nlmsg["dst_len"]
        return ip_network(f"{ip}/{mask}")

    @property
    def dst(self):
        return self.dest

    @property
    def source(self) -> IPv4Address | IPv6Address | None:
        if (source := self.nlmsg.get_attr("RTA_PREFSRC")) is None:
            return None
        return ip_address(source)

    @property
    def gateway(self) -> IPv4Address | IPv6Address | None:
        if (gateway := self.nlmsg.get_attr("RTA_GATEWAY")) is None:
            return None
        return ip_address(gateway)

    @property
    def oif(self):
        return self.nlmsg.get_attr("RTA_OIF")

    @property
    def proto(self):
        return self.nlmsg["proto"]

    @cached_property
    def proto_name(self):
        return RtProtosFile().get_rt_name(self.proto)

    @property
    def priority(self):
        return self.nlmsg.get_attr("RTA_PRIORITY")

    @property
    def scope(self):
        return self.nlmsg["scope"]

    @cached_property
    def scope_name(self):
        return RtScopesFile().get_rt_name(self.scope)

    @property
    def mtu(self):
        return (
            self.nlmsg.get_attr("RTA_METRICS").get_attr("RTAX_MTU")
            if self.nlmsg.get_attr("RTA_METRICS")
            else None
        )

    def is_default_route(self):
        return self.dest is None

    def __str__(self):
        s = ''
        if self.rt_type:
            s += f"{self.rt_type_name} "
        s += "default" if self.is_default_route() else str(self.dest)
        if self.gateway:
            s += f" via {self.gateway}"
        if self.oif:
            s += f" dev {self.oifname}"
        if self.proto:
            s += f" proto {self.proto_name}"
        if self.source:
            s += f" src {self.source}"
        if self.priority:
            s += f" metric {self.priority}"
        if self.mtu:
            s += f" mtu {self.mtu}"
        if self.scope:
            s += f" scope {self.scope_name}"
        if self.table:
            s += f" table {self.table_name}"
        return s

    def __repr__(self):
        return f"Route ({self})"


class WiRouteRoute(AsyncIPRoute):
    """ip-route part of WiRoute()."""

    async def dump_routes(self, **matches):
        link_index2nlmsg = {
            link["index"]: link async for link in await self.link("dump")
        }
        async for nlmsg in await self.route("dump", **matches):
            route = RouteView(nlmsg)
            if (link_nlmsg := link_index2nlmsg.get(route.oif)) is not None:
                route.update_link_nlmsg(link_nlmsg)
            yield route

    async def get_route_view(self, **matches) -> RouteView:
        """Return the first route found by dump_routes()

        Raise RouteDoesNotExist if no route matches.
        """
        async for route in self.dump_routes(**matches):
            return route
        raise RouteDoesNotExist(errno.ESRCH, f"{matches}")

    @asynccontextmanager
    async def temp_route(
        self, dst: str = "default", *, keep_on_error: bool = True, **kwargs
    ) -> AsyncIterator[RouteView]:
        """Create a route and delete it on exit.

        Yield the route view. ``dst="default"`` is the default route of
        the main table. If ``keep_on_error`` is True (default), the route
        is not deleted when the block raises.
        """
        params = {"dst": dst, **kwargs}
        params.setdefault("family", route_family(params))
        async with temp_object(
            create=lambda: self.route("add", **params),
            fetch=lambda: self.get_route_view(**route_matches(params)),
            delete=lambda route: self.route("del", route=route, **params),
            gone=RouteDoesNotExist,
            keep_on_error=keep_on_error,
        ) as route:
            yield route

    async def get_ipv4_routes_for(self, dst: str):
        for nlmsg in await self.route("get", dst=dst, family=AF_INET):
            route = RouteView(nlmsg)
            link_nlmsg = (await self.link("get", index=route.oif))[0]
            route.update_link_nlmsg(link_nlmsg)
            yield route

    async def route(self, *args, route: RouteView | None = None, **kwargs):
        """Override route() method to allow RouteView objects

        ``oif`` and ``iif`` accept a WiRouteLinkView, an interface name,
        an ifinfmsg or a plain ifindex.
        """
        for key in ("oif", "iif"):
            if (value := kwargs.get(key)) is not None:
                kwargs[key] = await self.link_ref(value)
        if route is not None:
            kwargs.setdefault("family", route.family)
            kwargs.setdefault("type", route.rt_type_name)
            if (table := route.table) is not None:
                kwargs.setdefault("table", table)
            kwargs.setdefault(
                "dst",
                "default" if route.is_default_route() else str(route.dst),
            )
        return await super().route(*args, **kwargs)
