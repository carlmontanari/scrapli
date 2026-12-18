import ctypes
import gc
import logging

import pytest

from scrapli import (
    AuthOptions,
    Netconf,
    NetconfOptions,
    SessionOptions,
    TransportTestOptions,
)
from scrapli.exceptions import OperationException
from scrapli.ffi_types import ZigSlice, capabilities_callback_wrapper

HELLO_XML = (
    b'<hello xmlns="urn:ietf:params:xml:ns:netconf:base:1.0">'
    b"<capabilities>"
    b"<capability>urn:ietf:params:xml:ns:netconf:base:1.0</capability>"
    b"<capability>urn:ietf:params:xml:ns:netconf:base:1.1</capability>"
    b"</capabilities>"
    b"<session-id>10</session-id>"
    b"</hello>"
)


def test_capabilities_callback_wrapper_retains_slice_across_gc():
    seen: list[list[str]] = []
    expected_cap = "urn:custom:capability:" + ("a" * 128)

    def cb(caps: list[str]) -> list[str]:
        seen.append(caps)
        return [expected_cap]

    wrapped = capabilities_callback_wrapper(cb)
    inp = ZigSlice(content=HELLO_XML)

    addr = wrapped(0, ctypes.pointer(inp))
    assert addr != 0

    gc.collect()
    _ = [bytearray(256) for _ in range(128)]
    gc.collect()

    out = ZigSlice.from_address(addr)
    expected_xml = f"<capability>{expected_cap}</capability>"
    assert out.len == len(expected_xml)
    assert out.get_decoded_contents() == expected_xml
    assert seen == [
        [
            "urn:ietf:params:xml:ns:netconf:base:1.0",
            "urn:ietf:params:xml:ns:netconf:base:1.1",
        ]
    ]


def test_capabilities_callback_wrapper_exception_returns_empty_slice(caplog):
    def bad_cb(caps: list[str]) -> list[str]:
        raise RuntimeError("user callback error")

    wrapped = capabilities_callback_wrapper(bad_cb)
    inp = ZigSlice(content=HELLO_XML)

    with caplog.at_level(logging.ERROR, logger="scrapli.ffi_types"):
        addr = wrapped(0, ctypes.pointer(inp))

    assert addr != 0
    out = ZigSlice.from_address(addr)
    assert out.len == 0
    assert out.get_contents() == b""
    assert "exception raised in netconf capabilities callback" in caplog.text


def test_capabilities_callback_wrapper_invalid_xml_returns_empty_slice(caplog):
    wrapped = capabilities_callback_wrapper(lambda caps: caps)
    inp = ZigSlice(content=b"<not-valid-xml")

    with caplog.at_level(logging.ERROR, logger="scrapli.ffi_types"):
        addr = wrapped(0, ctypes.pointer(inp))

    assert addr != 0
    out = ZigSlice.from_address(addr)
    assert out.len == 0
    assert out.get_contents() == b""
    assert "exception raised in netconf capabilities callback" in caplog.text


def test_netconf_open_with_raising_capabilities_callback(tmp_path):
    fixture = tmp_path / "hello.txt"
    fixture.write_bytes(b"(root@localhost) root's password:\n" + HELLO_XML + b"]]>]]>\n")

    def bad_cb(caps: list[str]) -> list[str]:
        raise RuntimeError("user callback error")

    nc = Netconf(
        host="localhost",
        options=NetconfOptions(capabilities_callback=bad_cb),
        auth_options=AuthOptions(username="root", password="password"),
        session_options=SessionOptions(
            read_size=1,
            operation_max_search_depth=32,
            operation_timeout_s=2,
        ),
        transport_options=TransportTestOptions(f=str(fixture)),
    )
    try:
        with pytest.raises(OperationException):
            nc.open()
    finally:
        nc._free()
