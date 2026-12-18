import ctypes
import gc

from scrapli.ffi_types import CapabilitiesCallbackWrapper, ZigSlice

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

    wrapped = CapabilitiesCallbackWrapper.wrap(cb)
    inp = ZigSlice(content=HELLO_XML)

    addr = wrapped(0, ctypes.pointer(inp))
    assert addr != 0

    # force gc stuff, cause the allocator to churn a bit, gc again just for kicks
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
