"""scrapli.session"""

from collections.abc import Callable
from ctypes import c_char_p, c_size_t, c_uint64, pointer
from dataclasses import dataclass, field

from scrapli.cli_result import DecodeErrorHandling
from scrapli.ffi_options import DriverOptionsPointer
from scrapli.ffi_types import (
    RecorderCallback,
    c_string_len,
    recorder_callback_wrapper,
    to_c_string,
)
from scrapli.helper import second_to_nano

DEFAULT_OPERATION_TIMEOUT_NS = 10_000_000_000


@dataclass
class Options:
    """
    Options holds session related options to pass to the ffi layer.

    Args:
        read_size: read size
        return_char: return char
        operation_timeout_s: operation timeout in s, ignored if operation_timeout_ns set
        operation_timeout_ns: operation timeout in ns
        operation_max_search_depth: operation maximum search depth
        recorder_path: path for session recorder output to write to
        result_decode_errors: sets bytes decode error handling

    Returns:
        None

    Raises:
        N/A

    """

    read_size: int | None = None
    read_min_delay_ns: int | None = None
    read_max_delay_ns: int | None = None
    return_char: str | None = None
    operation_timeout_s: int | None = None
    operation_timeout_ns: int | None = None
    operation_max_search_depth: int | None = None
    scratch_initial_size: int | None = None
    scratch_retain_max: int | None = None
    recorder_path: str | None = None
    recorder_callback: Callable[[str], None] | None = None
    result_decode_errors: DecodeErrorHandling = "strict"

    _return_char: c_char_p | None = field(init=False, default=None, repr=False)
    _recorder_path: c_char_p | None = field(init=False, default=None, repr=False)
    _recorder_callback: RecorderCallback | None = field(init=False, default=None, repr=False)

    def __post_init__(self) -> None:
        if self.operation_timeout_s is not None or self.operation_timeout_ns is not None:
            if self.operation_timeout_ns is None and self.operation_timeout_s is not None:
                self.operation_timeout_ns = second_to_nano(d=self.operation_timeout_s)

    def apply(self, *, options: DriverOptionsPointer) -> None:  # noqa: C901
        """
        Applies the options to the given options struct.

        Should not be called directly/by users.

        Args:
            options: the options struct to write set options to

        Returns:
            None

        Raises:
            N/A

        """
        if self.read_size is not None:
            options.contents.session.read_size = pointer(c_uint64(self.read_size))

        if self.read_min_delay_ns is not None:
            options.contents.session.read_min_delay_ns = pointer(c_uint64(self.read_min_delay_ns))

        if self.read_max_delay_ns is not None:
            options.contents.session.read_max_delay_ns = pointer(c_uint64(self.read_max_delay_ns))

        if self.return_char is not None:
            self._return_char = to_c_string(self.return_char)

            options.contents.session.return_char = self._return_char
            options.contents.session.return_char_len = c_size_t(c_string_len(self.return_char))

        if self.operation_timeout_ns is not None:
            options.contents.session.operation_timeout_ns = pointer(
                c_uint64(self.operation_timeout_ns)
            )

        if self.operation_max_search_depth is not None:
            options.contents.session.operation_max_search_depth = pointer(
                c_uint64(self.operation_max_search_depth)
            )

        if self.scratch_initial_size is not None:
            options.contents.session.scratch_initial_size = pointer(
                c_uint64(self.scratch_initial_size)
            )

        if self.scratch_retain_max is not None:
            options.contents.session.scratch_retain_max = pointer(c_uint64(self.scratch_retain_max))

        if self.recorder_path is not None:
            self._recorder_path = to_c_string(self.recorder_path)

            options.contents.session.record_destination = self._recorder_path
            options.contents.session.record_destination_len = c_size_t(
                c_string_len(self.recorder_path)
            )
        elif self.recorder_callback is not None:
            self._recorder_callback = recorder_callback_wrapper(self.recorder_callback)

            options.contents.session.record_callback = self._recorder_callback

    def __repr__(self) -> str:
        """
        Magic repr method for Options object

        Args:
            N/A

        Returns:
            str: repr for Options object

        Raises:
            N/A

        """
        return (
            # it will probably be "canonical" to import Options as SessionOptions, so we'll make
            # the repr do that too
            f"Session{self.__class__.__name__}("
            f"read_size={self.read_size!r}, "
            f"return_char={self.return_char!r}, "
            f"operation_timeout_ns={self.operation_timeout_ns!r}, "
            f"operation_max_search_depth={self.operation_max_search_depth!r}, "
            f"recorder_path={self.recorder_path!r}, "
            f"recorder_callback={self.recorder_callback!r})"
        )
