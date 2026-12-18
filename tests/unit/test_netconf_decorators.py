from pathlib import Path
from unittest.mock import Mock

import pytest

from scrapli import AuthOptions, Netconf, SessionOptions, TransportTestOptions
from scrapli.netconf_decorators import handle_operation_timeout, handle_operation_timeout_async


def test_handle_operation_timeout_unmodified():
    n = Netconf(
        host="localhost",
    )

    n.ffi_mapping = Mock()

    @handle_operation_timeout
    def fooer(cls, *, operation_timeout_ns: int | None = None) -> str:
        return "foo'd"

    n.fooer = fooer

    n.fooer(n)

    assert n.ffi_mapping.session_mapping.set_operation_timeout_ns.called is False


@pytest.mark.asyncio
async def test_handle_operation_timeout_async_unmodified():
    n = Netconf(
        host="localhost",
    )

    n.ffi_mapping = Mock()

    @handle_operation_timeout_async
    async def fooer(cls, *, operation_timeout_ns: int | None = None) -> str:
        return "foo'd"

    n.fooer = fooer

    await n.fooer(n)

    assert n.ffi_mapping.session_mapping.set_operation_timeout_ns.called is False


def test_handle_operation_timeout_modified():
    n = Netconf(
        host="localhost",
    )

    n.ffi_mapping = Mock()
    n.ffi_mapping.session_mapping.set_operation_timeout_ns = Mock(return_value=0)
    n.ptr = 1

    @handle_operation_timeout
    def fooer(cls, *, operation_timeout_ns: int | None = None) -> str:
        return "foo'd"

    n.fooer = fooer

    n.fooer(n, operation_timeout_ns=1)

    assert n.ffi_mapping.session_mapping.set_operation_timeout_ns.called is True


@pytest.mark.asyncio
async def test_handle_operation_timeout_async_modified():
    n = Netconf(
        host="localhost",
    )

    n.ffi_mapping = Mock()
    n.ffi_mapping.session_mapping.set_operation_timeout_ns = Mock(return_value=0)
    n.ptr = 1

    @handle_operation_timeout_async
    async def fooer(cls, *, operation_timeout_ns: int | None = None) -> str:
        return "foo'd"

    n.fooer = fooer

    await n.fooer(n, operation_timeout_ns=1)

    assert n.ffi_mapping.session_mapping.set_operation_timeout_ns.called is True


def test_netconf_open_close_with_operation_timeout_ns():
    fixture = str(Path(__file__).parent / "fixtures/netconf/get-config")
    n = Netconf(
        host="localhost",
        auth_options=AuthOptions(username="root", password="password"),
        session_options=SessionOptions(
            read_size=1,
            operation_max_search_depth=32,
            operation_timeout_s=10,
        ),
        transport_options=TransportTestOptions(f=fixture),
    )

    open_res = n.open(operation_timeout_ns=5_000_000_000)
    assert open_res.failed is False
    assert n.ptr is not None

    close_res = n.close(operation_timeout_ns=5_000_000_000)
    assert close_res.failed is False
    assert n.ptr is None


@pytest.mark.asyncio
async def test_netconf_open_close_async_with_operation_timeout_ns():
    fixture = str(Path(__file__).parent / "fixtures/netconf/get-config")
    n = Netconf(
        host="localhost",
        auth_options=AuthOptions(username="root", password="password"),
        session_options=SessionOptions(
            read_size=1,
            operation_max_search_depth=32,
            operation_timeout_s=10,
        ),
        transport_options=TransportTestOptions(f=fixture),
    )

    open_res = await n.open_async(operation_timeout_ns=5_000_000_000)
    assert open_res.failed is False
    assert n.ptr is not None

    close_res = await n.close_async(operation_timeout_ns=5_000_000_000)
    assert close_res.failed is False
    assert n.ptr is None
