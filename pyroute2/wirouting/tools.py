from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager
from functools import cached_property
from typing import TypeVar

from pyroute2.netlink.exceptions import NetlinkError

T = TypeVar("T")


class Cacheable:
    """Class with clear_cached method who clear all methods
    cached_property decorator
    """

    def clear_cache(self):
        """Clear all methods with cache_property decorator"""
        for attr_name in dir(self.__class__):
            class_attr = getattr(self.__class__, attr_name)
            if isinstance(class_attr, cached_property):
                if attr_name in self.__dict__:
                    del self.__dict__[attr_name]


@asynccontextmanager
async def temp_object(
    create: Callable[[], Awaitable[None]],
    fetch: Callable[[], Awaitable[T]],
    delete: Callable[[T], Awaitable[None]],
    *,
    gone: type[NetlinkError],
    keep_on_error: bool = True,
) -> AsyncIterator[T]:
    """Create an object, yield its view, delete it on exit.

    ``create`` adds the object, ``fetch`` returns the view used to yield
    it, ``delete`` gets that view back and removes the object. A
    ``gone`` exception raised by ``delete`` is ignored: the object has
    already been removed, typically from within the block. If
    ``keep_on_error`` is True (default), the object is not deleted when
    the block raises, so it can be inspected afterwards.
    """
    await create()
    obj = await fetch()
    cleanup = True
    try:
        yield obj
    except Exception:
        cleanup = not keep_on_error
        raise
    finally:
        if cleanup:
            try:
                await delete(obj)
            except gone:
                pass
