"""scrapli.ffi_types"""

import xml.etree.ElementTree as ET
from collections.abc import Callable
from ctypes import (
    CFUNCTYPE,
    POINTER,
    Structure,
)
from ctypes import _CFuncPtr as FuncPtr  # type: ignore[attr-defined]
from ctypes import (
    _Pointer,
    addressof,
    c_bool,
    c_char_p,
    c_int,
    c_size_t,
    c_uint8,
    c_uint16,
    c_uint32,
    c_uint64,
    c_void_p,
    cast,
    create_string_buffer,
    memmove,
    pointer,
    string_at,
)
from dataclasses import dataclass
from enum import IntEnum
from logging import CRITICAL, DEBUG, FATAL, INFO, NOTSET, WARN, Logger, getLogger
from typing import TYPE_CHECKING, Any, ClassVar, TypeAlias

from scrapli.exceptions import (
    CancelledException,
    DriverException,
    EOFException,
    FFIException,
    InvalidArgumentException,
    OperationException,
    OutOfMememoryException,
    ScrapliException,
    SessionException,
    TimeoutException,
    TransportException,
)

logger = getLogger(__name__)

DriverPointer = c_void_p
OptionsPointer = c_void_p
OperationId: TypeAlias = c_uint32

if TYPE_CHECKING:
    OperationIdPointer: TypeAlias = _Pointer[OperationId]

    CancelPointer: TypeAlias = _Pointer[c_bool]
    BoolPointer: TypeAlias = _Pointer[c_bool]

    IntPointer: TypeAlias = _Pointer[c_int]
    U8Pointer: TypeAlias = _Pointer[c_uint8]
    U16Pointer: TypeAlias = _Pointer[c_uint16]
    U32Pointer: TypeAlias = _Pointer[c_uint32]
    U64Pointer: TypeAlias = _Pointer[c_uint64]
    USizePointer: TypeAlias = _Pointer[c_size_t]

    StringPointer: TypeAlias = _Pointer[c_char_p]

else:
    OperationIdPointer: TypeAlias = POINTER(OperationId)

    CancelPointer: TypeAlias = POINTER(c_bool)
    BoolPointer: TypeAlias = POINTER(c_bool)

    IntPointer: TypeAlias = POINTER(c_int)
    U8Pointer: TypeAlias = POINTER(c_uint8)
    U16Pointer: TypeAlias = POINTER(c_uint16)
    U32Pointer: TypeAlias = POINTER(c_uint32)
    U64Pointer: TypeAlias = POINTER(c_uint64)
    USizePointer: TypeAlias = POINTER(c_size_t)

    StringPointer: TypeAlias = POINTER(c_char_p)


def _create_buffer(size: int, init: bytes | None = None) -> Any:
    """
    Create a raw byte buffer of the given size, optionally initialized with `init`.

    This exists (rather than just doing `(c_uint8 * size)()` inline) because ctypes caches every
    dynamically created array type (`c_uint8 * n`, `c_uint64 * n`, and any `POINTER()` of those)
    in a module level cache that is never evicted. Any time we build one of those with a size that
    varies at runtime (output lengths, payload lengths, etc.) we pin a brand new type for every
    distinct size, forever -- in a long running process that is a leak. `create_string_buffer` goes
    through a single pre-existing `c_char` array type so it does not have this problem. The same
    reasoning is why `ZigSlice.get_contents` uses `string_at` rather than casting to an array
    type. See #425.

    Args:
        size: size of the buffer in bytes
        init: optional bytes to copy into the buffer

    Returns:
        Any: the ctypes buffer (a `c_char` array)

    Raises:
        N/A

    """
    if init is not None:
        return create_string_buffer(init, size)

    return create_string_buffer(size)


class Cancel:
    """Wrapper to provide ergonomic cancellation for ops."""

    def __init__(self) -> None:
        self._v = c_bool(False)

    def _to_ffi(self) -> CancelPointer:
        return pointer(self._v)

    def cancel(self) -> None:
        """Send the cancellation signal for the operation."""
        self._v.value = True

    @property
    def cancelled(self) -> bool:
        """Returns the cancellation state."""
        return self._v.value


class LibScrapliFFIResult(IntEnum):
    """
    Mapping to libscrapli ffi results/errors.

    Many operations expose/return a uint8 where 0 is success, and any non-zero value indicates an
    error of some kind. Typically the "real" errors are not happening at the ffi driver layer,
    and instead are happening in the actual Cli/Netconf objects in zig and written into the error
    results, however sometimes we can catch/see memory related errors etc. because of this enum so
    we get a bit of extra debug/troubleshooting info.

    Args:
        N/A

    Returns:
        None

    Raises:
        N/A

    """

    SUCCESS = 0
    UNKNOWN = 1
    OUT_OF_MEMORY = 2
    EOF = 3
    CANCELLED = 4
    TIMEOUT = 5
    DRIVER = 6
    SESSION = 7
    TRANSPORT = 8
    OPERATION = 9
    INVALID_ARGUMENT = 10

    @classmethod
    def _missing_(cls, value: object) -> "LibScrapliFFIResult":
        # enum hook (not called anywhere directly) -- Enum calls this when LibScrapliFFIResult(x)
        # gets a value that isnt a member. a code we dont know about (i.e. a newer libscrapli) is
        # still an error, so map it to UNKNOWN rather than letting Enum raise a ValueError. just a
        # weird enum thing i guess with the "sunder" (single under) method...
        return cls.UNKNOWN

    def raise_if_error(
        self,
        message: str,
    ) -> None:
        """
        Raises an exception from the result or returns cleanly for success

        Args:
            message: the message to push into the exception being raised.

        Returns:
            N/A

        Raises:
            ScrapliException: the libscrapli exception matching the result (i.e. TimeoutException
                for a timeout result), FFIException if the result is unknown.

        """
        if self == LibScrapliFFIResult.SUCCESS:
            return

        raise _FFI_RESULT_EXCEPTIONS.get(self, FFIException)(message)


_FFI_RESULT_EXCEPTIONS: dict[LibScrapliFFIResult, type[ScrapliException]] = {
    LibScrapliFFIResult.OUT_OF_MEMORY: OutOfMememoryException,
    LibScrapliFFIResult.EOF: EOFException,
    LibScrapliFFIResult.CANCELLED: CancelledException,
    LibScrapliFFIResult.TIMEOUT: TimeoutException,
    LibScrapliFFIResult.DRIVER: DriverException,
    LibScrapliFFIResult.SESSION: SessionException,
    LibScrapliFFIResult.TRANSPORT: TransportException,
    LibScrapliFFIResult.OPERATION: OperationException,
    LibScrapliFFIResult.INVALID_ARGUMENT: InvalidArgumentException,
}


class ZigU64Slice(Structure):
    """
    A struct representing a slice of u64 in zig.

    Args:
        N/A

    Returns:
        None

    Raises:
        N/A

    """

    # fields must be declared this way to be c types compatible
    _fields_: ClassVar[list[tuple[str, Any]]] = [
        ("ptr", POINTER(c_uint64)),
        ("len", c_size_t),
    ]

    def __init__(
        self,
        size: c_uint64 | None = None,
        vals: list[int] | None = None,
    ):
        super().__init__()

        if vals is not None:
            size = c_uint64(len(vals))

        if size is None:
            raise ValueError("size or vals required")

        self._buf = _create_buffer(8 * size.value)
        self.ptr = cast(self._buf, POINTER(c_uint64))
        self.len = size.value

        if vals is not None:
            for idx, val in enumerate(vals):
                self.ptr[idx] = val

    def get_contents(self) -> list[int]:
        """
        Return the contents of the slice as a list of ints.

        Args:
            N/A

        Returns:
            list[int]: the slice contents

        Raises:
            N/A

        """
        return [self.ptr[i] for i in range(self.len)]


if TYPE_CHECKING:
    ZigU64SlicePointer: TypeAlias = _Pointer[ZigU64Slice]
else:
    ZigU64SlicePointer: TypeAlias = POINTER(ZigU64Slice)


class ZigSlice(Structure):
    """
    A struct representing a slice of u8 (a string) in zig.

    Args:
        N/A

    Returns:
        None

    Raises:
        N/A

    """

    _fields_: ClassVar[list[tuple[str, Any]]] = [
        (
            "ptr",
            POINTER(c_uint8),
        ),
        ("len", c_size_t),
    ]

    def __init__(
        self,
        size: c_size_t | c_uint64 | None = None,
        content: bytes | None = None,
    ):
        super().__init__()

        if content is not None:
            size = c_size_t(len(content))

        if size is None:
            raise ValueError("size or content required")

        self._buf = _create_buffer(size.value)
        self.ptr = cast(self._buf, POINTER(c_uint8))
        self.len = size.value

        if content is not None:
            memmove(self.ptr, content, len(content))

    def get_contents(self) -> bytes:
        """
        Return the contents of the slice as bytes.

        Args:
            N/A

        Returns:
            bytes: the slice contents

        Raises:
            N/A

        """
        return string_at(self.ptr, self.len)

    def get_decoded_contents(self) -> str:
        """
        Return the contents of the slice as str.

        Args:
            N/A

        Returns:
            bytes: the slice contents

        Raises:
            N/A

        """
        return self.get_contents().decode()


if TYPE_CHECKING:
    ZigSlicePointer: TypeAlias = _Pointer[ZigSlice]
else:
    ZigSlicePointer: TypeAlias = POINTER(ZigSlice)


def to_c_string(s: str | bytes) -> c_char_p:
    """
    Accepts a string and converts it to a c_char_p.

    Args:
        s: the string-like thing to convert to a c_char_p

    Returns:
        c_char_p: the converted string

    Raises:
        N/A

    """
    if isinstance(s, str):
        return c_char_p(s.encode(encoding="utf-8"))

    return c_char_p(s)


@dataclass(frozen=True)
class CStringWithLen:
    """
    A c string and its length in *bytes* (not characters), for libscrapli ptr + len fields.

    Args:
        ptr: the c string
        len: the length of the c string in bytes

    Returns:
        None

    Raises:
        N/A

    """

    ptr: c_char_p
    len: int


def to_c_string_with_len(s: str | bytes) -> CStringWithLen:
    """
    Accepts a string and converts it to a c_char_p along with its length in bytes.

    Use this (rather than to_c_string) for anything handed to libscrapli as a pointer plus a length
    (basically that means for options) -- libscrapli slices exactly that many bytes, so the length
    must be the encoded length, not the number of characters. See #448.

    Args:
        s: the string-like thing to convert

    Returns:
        CStringWithLen: the converted string and its length in bytes

    Raises:
        N/A

    """
    b = s.encode(encoding="utf-8") if isinstance(s, str) else s

    return CStringWithLen(ptr=c_char_p(b), len=len(b))


LoggerCallbackC = CFUNCTYPE(c_void_p, c_size_t, c_uint8, ZigSlicePointer)
LoggerCallback: TypeAlias = FuncPtr


def ffi_logger_callback_wrapper(logger: Logger) -> LoggerCallback:
    """
    Closure that accepts logger instance and returns a ffi logger callback

    Args:
        logger: the logger to wrap for use in the zig bits

    Returns:
        LogerCallback: the logger callback

    Raises:
        N/A

    """

    def _cb(_: c_size_t, level: c_uint8, message: ZigSlicePointer) -> None:
        v = message.contents
        if v is None:
            return

        m = v.get_decoded_contents()

        match level:
            case 0:
                # no "trace" level in std logger, so just format to be clear which ones are trace
                logger.debug("TRACE: %s", m)
            case 1:
                logger.debug(m)
            case 2:
                logger.info(m)
            case 3:
                logger.warning(m)
            case 4:
                logger.critical(m)
            case 5:
                logger.fatal(m)
            case _:
                return

    return LoggerCallbackC(_cb)


def ffi_logger_level(logger: Logger) -> c_uint8:  # noqa: PLR0911
    """
    Returns a c string matching a libscrapli log level based on the given loggers configuration

    Args:
        logger: the logger we are getting the level from

    Returns:
        c_uint8: the level as a uint8 so libscrapli can cast that to the enum value

    Raises:
        N/A

    """
    level = logger.getEffectiveLevel()

    if level == NOTSET:
        return c_uint8(0)
    elif level == DEBUG:
        return c_uint8(1)
    elif level == INFO:
        return c_uint8(2)
    elif level == WARN:
        return c_uint8(3)
    elif level == CRITICAL:
        return c_uint8(4)
    elif level == FATAL:
        return c_uint8(5)
    else:
        return c_uint8(3)


RecorderCallbackC = CFUNCTYPE(c_void_p, c_size_t, ZigSlicePointer)
RecorderCallback: TypeAlias = FuncPtr


def recorder_callback_wrapper(cb: Callable[[str], None]) -> RecorderCallback:
    """
    Closure that accepts a session recorder callback and returns an ffi compatible wrapper

    Args:
        cb: the recorder to wrap for use in the zig bits

    Returns:
        RecorderCallback: the recorder callback

    Raises:
        N/A

    """

    def _cb(_: c_size_t, buf: ZigSlicePointer) -> None:
        v = buf.contents
        if not v:
            return

        return cb(v.get_decoded_contents())

    return RecorderCallbackC(_cb)


NetconfCapabilitesCallbackC = CFUNCTYPE(c_void_p, c_size_t, ZigSlicePointer)
NetconfCapabilitesCallback: TypeAlias = FuncPtr


class CapabilitiesCallbackWrapper:
    """
    Wraps a user netconf capabilities callback so it can be invoked from libscrapli.

    libscrapli reads the returned slice *after* the callback returns, so the instance holds a
    reference to the most recently returned ZigSlice to ensure it is not gc'd before then.

    Args:
        cb: the user provided capabilities callback

    Returns:
        None

    Raises:
        N/A

    """

    def __init__(self, cb: Callable[[list[str]], list[str]]) -> None:
        self.cb = cb
        self.out: ZigSlice | None = None

    def __call__(
        self,
        _: c_size_t,
        buf: ZigSlicePointer,
    ) -> int:
        """
        Invoke the user callback with the server capabilities, return the client capabilities.

        Any exception raised while parsing the server hello or in the user callback is logged and
        results in an empty slice being returned -- cant yeet an exception outa here otherwise we
        would send garbage to libscrapli and it would panic.

        Args:
            _: unused user data, exists to match the cfunctype signature
            buf: slice holding the server hello/caps xml (this one libscrapli owns)

        Returns:
            int: the address of the ZigSlice holding the serialized capability elements to
                include in the client hello

        Raises:
            N/A

        """
        try:
            v = buf.contents

            root = ET.fromstring(v.get_decoded_contents())

            caps = [
                elem.text or ""
                for elem in root.findall(
                    ".//nc:capability", {"nc": "urn:ietf:params:xml:ns:netconf:base:1.0"}
                )
            ]

            user_capabilities = self.cb(caps)

            out_elems = []

            for cap in user_capabilities:
                el = ET.Element("capability")
                el.text = cap
                out_elems.append(ET.tostring(el, encoding="unicode"))

            out_bytes = "".join(out_elems).encode()
        except Exception:
            logger.exception("exception raised in netconf capabilities callback")
            out_bytes = b""

        self.out = ZigSlice(content=out_bytes)

        return addressof(self.out)

    @classmethod
    def wrap(cls, cb: Callable[[list[str]], list[str]]) -> NetconfCapabilitesCallback:
        """
        Wrap a user netconf capabilities callback, returning an ffi compatible function pointer.

        Args:
            cb: the capabilities handler to wrap for use in the zig bits

        Returns:
            NetconfCapabilitesCallback: the ffi compatible capabilities callback

        Raises:
            N/A

        """
        return NetconfCapabilitesCallbackC(cls(cb=cb))
