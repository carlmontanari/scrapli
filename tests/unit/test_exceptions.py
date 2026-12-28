import asyncio
import gc
import os
import socket

import pytest

from scrapli import Cli, Netconf, SessionOptions, TransportSsh2Options
from scrapli.exceptions import (
    AllocationException,
    CancelledException,
    DriverException,
    EOFException,
    FFIException,
    InvalidArgumentException,
    NotOpenedException,
    OperationException,
    OutOfMememoryException,
    SessionException,
    TimeoutException,
    TransportException,
    operation_exception,
)
from scrapli.ffi_types import Cancel, LibScrapliFFIResult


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
    """A localhost TCP listener that accepts connections without sending an SSH banner."""
    with socket.socket() as server:
        server.bind(("127.0.0.1", 0))
        server.listen()

        yield server.getsockname()[1]


@pytest.mark.parametrize(argnames="driver", argvalues=(Cli, Netconf), ids=("cli", "netconf"))
def test_open_connection_refused(driver, closed_port):
    conn = driver(host="127.0.0.1", port=closed_port)

    with pytest.raises(SessionException) as exc:
        conn.open()

    assert "connection refused" in str(exc.value)
    assert conn.ptr is None
    assert conn.poll_fd == 0


def _track_poll_fd(conn, allocated_fds: list[int], on_alloc=None) -> None:
    orig_open_alloc = conn._open_alloc

    def _capture_poll_fd() -> None:
        conn._open_alloc = orig_open_alloc
        orig_open_alloc()
        allocated_fds.append(conn.poll_fd)

        if on_alloc is not None:
            on_alloc()

    conn._open_alloc = _capture_poll_fd


@pytest.mark.parametrize(argnames="driver", argvalues=(Cli, Netconf), ids=("cli", "netconf"))
@pytest.mark.parametrize(
    argnames="use_context_manager",
    argvalues=(False, True),
    ids=("direct", "context-manager"),
)
def test_open_timeout_frees_driver(driver, use_context_manager, silent_tcp_port):
    conn = driver(
        host="127.0.0.1",
        port=silent_tcp_port,
        transport_options=TransportSsh2Options(),
        session_options=SessionOptions(operation_timeout_ns=200_000_000),
    )

    allocated_fds: list[int] = []
    _track_poll_fd(conn=conn, allocated_fds=allocated_fds)

    cancel = Cancel()

    with pytest.raises(TimeoutException):
        if use_context_manager:
            with conn:
                pass
        else:
            conn.open(operation_timeout_ns=250_000_000, cancel=cancel)

    assert len(allocated_fds) == 1
    assert allocated_fds[0] > 0
    assert conn.ptr is None
    assert conn.poll_fd == 0
    assert cancel.cancelled is False

    with pytest.raises(OSError):
        os.fstat(allocated_fds[0])

    with pytest.raises(NotOpenedException):
        conn.close()

    del conn
    gc.collect()


@pytest.mark.asyncio
@pytest.mark.parametrize(argnames="driver", argvalues=(Cli, Netconf), ids=("cli", "netconf"))
@pytest.mark.parametrize(
    argnames="use_context_manager",
    argvalues=(False, True),
    ids=("direct", "context-manager"),
)
async def test_open_async_timeout_frees_driver(driver, use_context_manager, silent_tcp_port):
    conn = driver(
        host="127.0.0.1",
        port=silent_tcp_port,
        transport_options=TransportSsh2Options(),
        session_options=SessionOptions(operation_timeout_ns=200_000_000),
    )

    allocated_fds: list[int] = []
    _track_poll_fd(conn=conn, allocated_fds=allocated_fds)

    cancel = Cancel()

    with pytest.raises(TimeoutException):
        if use_context_manager:
            async with conn:
                pass
        else:
            await conn.open_async(operation_timeout_ns=250_000_000, cancel=cancel)

    assert len(allocated_fds) == 1
    assert allocated_fds[0] > 0
    assert conn.ptr is None
    assert conn.poll_fd == 0
    assert cancel.cancelled is False

    with pytest.raises(OSError):
        os.fstat(allocated_fds[0])

    with pytest.raises(NotOpenedException):
        await conn.close_async()

    del conn
    gc.collect()


@pytest.mark.asyncio
@pytest.mark.parametrize(argnames="driver", argvalues=(Cli, Netconf), ids=("cli", "netconf"))
async def test_open_async_cancelled_frees_driver(driver, silent_tcp_port):
    conn = driver(
        host="127.0.0.1",
        port=silent_tcp_port,
        transport_options=TransportSsh2Options(),
        session_options=SessionOptions(operation_timeout_ns=5_000_000_000),
    )

    allocated_fds: list[int] = []
    alloc_done = asyncio.Event()
    _track_poll_fd(conn=conn, allocated_fds=allocated_fds, on_alloc=alloc_done.set)

    async def _connect(target) -> None:
        async with target:
            pass

    task = asyncio.create_task(_connect(conn))
    await alloc_done.wait()
    await asyncio.sleep(0.05)

    task.cancel()

    with pytest.raises(asyncio.CancelledError):
        await task

    assert len(allocated_fds) == 1
    assert allocated_fds[0] > 0
    assert conn.ptr is None
    assert conn.poll_fd == 0

    with pytest.raises(OSError):
        os.fstat(allocated_fds[0])

    with pytest.raises(NotOpenedException):
        await conn.close_async()

    del conn
    gc.collect()


@pytest.mark.parametrize(argnames="driver", argvalues=(Cli, Netconf), ids=("cli", "netconf"))
def test_open_immediate_ffi_error_frees_driver(driver, monkeypatch):
    conn = driver(host="127.0.0.1", port=22)

    allocated_fds: list[int] = []
    _track_poll_fd(conn=conn, allocated_fds=allocated_fds)

    mapping = conn.ffi_mapping.cli_mapping if driver is Cli else conn.ffi_mapping.netconf_mapping
    monkeypatch.setattr(mapping, "_open", lambda *_: int(LibScrapliFFIResult.OPERATION))

    with pytest.raises(OperationException):
        conn.open()

    assert len(allocated_fds) == 1
    assert allocated_fds[0] > 0
    assert conn.ptr is None
    assert conn.poll_fd == 0

    with pytest.raises(OSError):
        os.fstat(allocated_fds[0])


@pytest.mark.parametrize(argnames="driver", argvalues=(Cli, Netconf), ids=("cli", "netconf"))
def test_open_alloc_null_ptr_raises_allocation_exception(driver, monkeypatch):
    conn = driver(host="127.0.0.1", port=22)

    mapping = conn.ffi_mapping.cli_mapping if driver is Cli else conn.ffi_mapping.netconf_mapping
    monkeypatch.setattr(mapping, "alloc", lambda **_: None)

    with pytest.raises(AllocationException):
        conn.open()

    assert conn.ptr is None
    assert conn.poll_fd == 0


@pytest.mark.parametrize(argnames="driver", argvalues=(Cli, Netconf), ids=("cli", "netconf"))
def test_open_alloc_poll_fd_error_frees_driver(driver, monkeypatch):
    conn = driver(host="127.0.0.1", port=22)

    allocated_fds: list[int] = []
    orig_get_poll_fd = conn.ffi_mapping.shared_mapping.get_poll_fd

    def _capture_and_fail_poll_fd(ptr):
        allocated_fds.append(int(orig_get_poll_fd(ptr=ptr)))

        return 0

    monkeypatch.setattr(conn.ffi_mapping.shared_mapping, "get_poll_fd", _capture_and_fail_poll_fd)

    with pytest.raises(AllocationException):
        conn.open()

    assert len(allocated_fds) == 1
    assert allocated_fds[0] > 0
    assert conn.ptr is None
    assert conn.poll_fd == 0

    with pytest.raises(OSError):
        os.fstat(allocated_fds[0])
