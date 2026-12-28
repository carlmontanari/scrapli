import asyncio
import os
import socket
import time

import pytest

from scrapli import Cli, Netconf, SessionOptions, TransportSsh2Options
from scrapli.exceptions import (
    CancelledException,
    DriverException,
    EOFException,
    FFIException,
    InvalidArgumentException,
    OperationException,
    OutOfMememoryException,
    SessionException,
    TimeoutException,
    TransportException,
    operation_exception,
)
from scrapli.ffi_types import LibScrapliFFIResult


@pytest.mark.parametrize(
    argnames=("error_name", "expected_type"),
    argvalues=(
        ("OutOfMemory", OutOfMememoryException),
        ("EOF", EOFException),
        ("Cancelled", CancelledException),
        ("TimeoutExceeded", TimeoutException),
        ("Driver", DriverException),
        ("Session", SessionException),
        ("Transport", TransportException),
        ("Operation", OperationException),
    ),
)
def test_operation_exception(error_name, expected_type):
    exc = operation_exception(error_name=error_name, last_error="boom")

    assert type(exc) is expected_type
    assert str(exc) == "operation failed: boom"


def test_operation_exception_no_last_error():
    assert str(operation_exception(error_name="TimeoutExceeded", last_error="")) == (
        "operation failed"
    )


def test_operation_exception_unknown_name():
    exc = operation_exception(error_name="SomethingNew", last_error="boom")

    assert type(exc) is OperationException
    assert str(exc) == "operation failed (SomethingNew): boom"


def test_ffi_result_success():
    LibScrapliFFIResult.SUCCESS.raise_if_error(message="nope")


@pytest.mark.parametrize(
    argnames=("result", "expected_type"),
    argvalues=(
        (LibScrapliFFIResult.UNKNOWN, FFIException),
        (LibScrapliFFIResult.OUT_OF_MEMORY, OutOfMememoryException),
        (LibScrapliFFIResult.EOF, EOFException),
        (LibScrapliFFIResult.CANCELLED, CancelledException),
        (LibScrapliFFIResult.TIMEOUT, TimeoutException),
        (LibScrapliFFIResult.DRIVER, DriverException),
        (LibScrapliFFIResult.SESSION, SessionException),
        (LibScrapliFFIResult.TRANSPORT, TransportException),
        (LibScrapliFFIResult.OPERATION, OperationException),
        (LibScrapliFFIResult.INVALID_ARGUMENT, InvalidArgumentException),
    ),
)
def test_ffi_result_raise_if_error(result, expected_type):
    with pytest.raises(expected_type) as exc:
        result.raise_if_error(message="boom")

    assert type(exc.value) is expected_type
    assert str(exc.value) == "boom"


def test_ffi_result_unknown_code():
    # a code from a newer libscrapli shouldnt blow up as a ValueError
    assert LibScrapliFFIResult(250) is LibScrapliFFIResult.UNKNOWN


@pytest.fixture
def closed_port():
    """A localhost port with nothing listening on it."""
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))

        return s.getsockname()[1]


@pytest.fixture
def silent_tcp_port():
    """A localhost TCP listener that accepts connections but never sends an SSH banner."""
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()

        yield server.getsockname()[1]


def _record_poll_fd(conn) -> list[int]:
    """Records the poll fd allocated during open -- a failed open resets conn.poll_fd to 0."""
    poll_fds: list[int] = []
    orig_alloc = conn._alloc

    def _alloc(**kwargs) -> None:
        orig_alloc(**kwargs)
        poll_fds.append(conn.poll_fd)

    conn._alloc = _alloc

    return poll_fds


def _assert_driver_freed(conn, poll_fds: list[int]) -> None:
    assert conn.ptr is None
    assert len(poll_fds) == 1

    # libscrapli closes the poll fd when the driver is freed
    with pytest.raises(OSError):
        os.fstat(poll_fds[0])


@pytest.mark.parametrize(argnames="driver", argvalues=(Cli, Netconf), ids=("cli", "netconf"))
def test_open_connection_refused(driver, closed_port):
    conn = driver(host="127.0.0.1", port=closed_port)
    poll_fds = _record_poll_fd(conn)

    with pytest.raises(SessionException) as exc:
        conn.open()

    assert "connection refused" in str(exc.value)

    _assert_driver_freed(conn, poll_fds)


@pytest.mark.asyncio
@pytest.mark.parametrize(argnames="driver", argvalues=(Cli, Netconf), ids=("cli", "netconf"))
async def test_open_async_cancelled_frees_driver(driver, silent_tcp_port):
    # a long operation timeout -- if the in flight open were not cancelled, freeing the driver
    # would block until libscrapli gave up on the silent host
    conn = driver(
        host="127.0.0.1",
        port=silent_tcp_port,
        transport_options=TransportSsh2Options(),
        session_options=SessionOptions(operation_timeout_ns=10_000_000_000),
    )
    poll_fds = _record_poll_fd(conn)

    task = asyncio.create_task(conn.open_async())
    await asyncio.sleep(0.1)

    start = time.monotonic()
    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task

    assert time.monotonic() - start < 2  # noqa:PLR2004

    _assert_driver_freed(conn, poll_fds)
