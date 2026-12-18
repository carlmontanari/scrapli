from pathlib import Path
from unittest.mock import Mock

import pytest

from scrapli import AuthOptions, Cli, LookupKeyValue, SessionOptions, TransportTestOptions
from scrapli.cli_decorators import handle_operation_timeout, handle_operation_timeout_async


def test_handle_operation_timeout_unmodified():
    c = Cli(
        definition_file_or_name="nokia_srlinux",
        host="localhost",
    )

    c.ffi_mapping = Mock()

    @handle_operation_timeout
    def fooer(cls, *, operation_timeout_ns: int | None = None) -> str:
        return "foo'd"

    c.fooer = fooer

    c.fooer(c)

    assert c.ffi_mapping.session_mapping.set_operation_timeout_ns.called is False


@pytest.mark.asyncio
async def test_handle_operation_timeout_async_unmodified():
    c = Cli(
        definition_file_or_name="nokia_srlinux",
        host="localhost",
    )

    c.ffi_mapping = Mock()

    @handle_operation_timeout_async
    async def fooer(cls, *, operation_timeout_ns: int | None = None) -> str:
        return "foo'd"

    c.fooer = fooer

    await c.fooer(c)

    assert c.ffi_mapping.session_mapping.set_operation_timeout_ns.called is False


def test_handle_operation_timeout_modified():
    c = Cli(
        definition_file_or_name="nokia_srlinux",
        host="localhost",
    )

    c.ffi_mapping = Mock()
    c.ffi_mapping.session_mapping.set_operation_timeout_ns = Mock(return_value=0)
    c.ptr = 1

    @handle_operation_timeout
    def fooer(cls, *, operation_timeout_ns: int | None = None) -> str:
        return "foo'd"

    c.fooer = fooer

    c.fooer(c, operation_timeout_ns=1)

    assert c.ffi_mapping.session_mapping.set_operation_timeout_ns.called is True


@pytest.mark.asyncio
async def test_handle_operation_timeout_async_modified():
    c = Cli(
        definition_file_or_name="nokia_srlinux",
        host="localhost",
    )

    c.ffi_mapping = Mock()
    c.ffi_mapping.session_mapping.set_operation_timeout_ns = Mock(return_value=0)
    c.ptr = 1

    @handle_operation_timeout_async
    async def fooer(cls, *, operation_timeout_ns: int | None = None) -> str:
        return "foo'd"

    c.fooer = fooer

    await c.fooer(c, operation_timeout_ns=1)

    assert c.ffi_mapping.session_mapping.set_operation_timeout_ns.called is True


def test_handle_operation_timeout_skips_reset_when_freed():
    c = Cli(
        definition_file_or_name="nokia_srlinux",
        host="localhost",
    )

    c.ffi_mapping = Mock()
    c.ffi_mapping.session_mapping.set_operation_timeout_ns = Mock(return_value=0)
    c.ptr = 1

    @handle_operation_timeout
    def closer(cls, *, operation_timeout_ns: int | None = None) -> str:
        cls.ptr = None
        return "closed"

    assert closer(c, operation_timeout_ns=1) == "closed"
    assert c.ffi_mapping.session_mapping.set_operation_timeout_ns.call_count == 1


@pytest.mark.asyncio
async def test_handle_operation_timeout_async_skips_reset_when_freed():
    c = Cli(
        definition_file_or_name="nokia_srlinux",
        host="localhost",
    )

    c.ffi_mapping = Mock()
    c.ffi_mapping.session_mapping.set_operation_timeout_ns = Mock(return_value=0)
    c.ptr = 1

    @handle_operation_timeout_async
    async def closer(cls, *, operation_timeout_ns: int | None = None) -> str:
        cls.ptr = None
        return "closed"

    assert await closer(c, operation_timeout_ns=1) == "closed"
    assert c.ffi_mapping.session_mapping.set_operation_timeout_ns.call_count == 1


def test_handle_operation_timeout_preserves_zero_session_timeout():
    c = Cli(
        definition_file_or_name="nokia_srlinux",
        host="localhost",
        session_options=SessionOptions(operation_timeout_ns=0),
    )

    c.ffi_mapping = Mock()
    c.ffi_mapping.session_mapping.set_operation_timeout_ns = Mock(return_value=0)
    c.ptr = 1

    @handle_operation_timeout
    def fooer(cls, *, operation_timeout_ns: int | None = None) -> str:
        return "foo'd"

    override_timeout_ns = 5_000_000_000
    fooer(c, operation_timeout_ns=override_timeout_ns)

    calls = c.ffi_mapping.session_mapping.set_operation_timeout_ns.call_args_list
    assert [call.args[1].value for call in calls] == [override_timeout_ns, 0]


def test_cli_open_close_with_operation_timeout_ns():
    fixture = str(Path(__file__).parent / "fixtures/cli/get-prompt")
    c = Cli(
        definition_file_or_name="arista_eos",
        host="localhost",
        auth_options=AuthOptions(
            username="admin",
            password="admin",
            lookups=[LookupKeyValue(key="enable", value="libscrapli")],
        ),
        session_options=SessionOptions(read_size=1),
        transport_options=TransportTestOptions(f=fixture),
    )

    open_res = c.open(operation_timeout_ns=5_000_000_000)
    assert open_res.failed is False
    assert c.ptr is not None

    close_res = c.close(operation_timeout_ns=5_000_000_000)
    assert close_res.failed is False
    assert c.ptr is None


@pytest.mark.asyncio
async def test_cli_open_close_async_with_operation_timeout_ns():
    fixture = str(Path(__file__).parent / "fixtures/cli/get-prompt")
    c = Cli(
        definition_file_or_name="arista_eos",
        host="localhost",
        auth_options=AuthOptions(
            username="admin",
            password="admin",
            lookups=[LookupKeyValue(key="enable", value="libscrapli")],
        ),
        session_options=SessionOptions(read_size=1),
        transport_options=TransportTestOptions(f=fixture),
    )

    open_res = await c.open_async(operation_timeout_ns=5_000_000_000)
    assert open_res.failed is False
    assert c.ptr is not None

    close_res = await c.close_async(operation_timeout_ns=5_000_000_000)
    assert close_res.failed is False
    assert c.ptr is None
