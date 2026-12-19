import socket

import pytest

from scrapli import Cli, Netconf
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


@pytest.mark.parametrize(argnames="driver", argvalues=(Cli, Netconf), ids=("cli", "netconf"))
def test_open_connection_refused(driver, closed_port):
    with pytest.raises(SessionException) as exc:
        driver(host="127.0.0.1", port=closed_port).open()

    assert "connection refused" in str(exc.value)
