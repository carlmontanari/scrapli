"""scrapli.transport"""

from abc import ABC, abstractmethod
from ctypes import c_bool, c_size_t, c_uint8, c_uint16, c_uint32, pointer
from dataclasses import dataclass, field
from enum import Enum

from scrapli.ffi_options import DriverOptionsPointer
from scrapli.ffi_types import CStringWithLen, to_c_string_with_len


class TransportKind(str, Enum):
    """
    Enum representing the transport kind

    Args:
        N/A

    Returns:
        None

    Raises:
        N/A

    """

    BIN = "bin"
    TELNET = "telnet"
    SSH2 = "ssh2"
    TEST = "test_"

    def _to_ffi(self) -> c_uint8:
        match self:
            case TransportKind.BIN:
                return c_uint8(0)
            case TransportKind.TELNET:
                return c_uint8(1)
            case TransportKind.SSH2:
                return c_uint8(2)
            case TransportKind.TEST:
                return c_uint8(3)
            case _:
                return c_uint8(0)


class Options(ABC):
    """
    Options is the base class for transport related option containers.

    Args:
        N/A

    Returns:
        None

    Raises:
        N/A

    """

    _transport_kind: TransportKind = TransportKind.BIN

    @property
    def transport_kind(self) -> TransportKind:
        """
        Returns/sets the encoded name of the selected transport kind

        Should not be called directly/by users.

        Args:
            N/A

        Returns:
            TransportKind: the selected transport kind

        Raises:
            OptionsException: if any option apply returns a non-zero return code.

        """
        if isinstance(self, BinOptions):
            self._transport_kind = TransportKind.BIN
        elif isinstance(self, Ssh2Options):
            self._transport_kind = TransportKind.SSH2
        elif isinstance(self, TelnetOptions):
            self._transport_kind = TransportKind.TELNET
        else:
            self._transport_kind = TransportKind.TEST

        return self._transport_kind

    @abstractmethod
    def apply(self, *, options: DriverOptionsPointer) -> None:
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
        raise NotImplementedError


@dataclass
class BinOptions(Options):
    """
    Options holds bin transport options to pass to the ffi layer.

    Args:
        bin: path to binary to use for the transport
        extra_open_args: extra args to pass to the binary
        override_open_args: override all "normal" scrapli args with these args
        ssh_config_path: path to ssh config file
        known_hosts_path: path to known hosts file
        enable_strict_key: enable ssh strict key checking
        term_height: set the terminal height
        term_width: set the terminal width

    Returns:
        None

    Raises:
        N/A

    """

    bin: str | None = None
    extra_open_args: list[str] | None = None
    override_open_args: list[str] | None = None
    ssh_config_path: str | None = None
    known_hosts_path: str | None = None
    enable_strict_key: bool | None = None
    term_height: int | None = None
    term_width: int | None = None

    _bin: CStringWithLen | None = field(init=False, default=None, repr=False)
    _extra_open_args: CStringWithLen | None = field(init=False, default=None, repr=False)
    _override_open_args: CStringWithLen | None = field(init=False, default=None, repr=False)
    _ssh_config_path: CStringWithLen | None = field(init=False, default=None, repr=False)
    _known_hosts_path: CStringWithLen | None = field(init=False, default=None, repr=False)

    def apply(self, *, options: DriverOptionsPointer) -> None:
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
        if self.bin is not None:
            self._bin = to_c_string_with_len(self.bin)

            options.contents.transport.bin.bin = self._bin.ptr
            options.contents.transport.bin.bin_len = c_size_t(self._bin.len)

        if self.extra_open_args is not None:
            joined_extra_open_args = " ".join(self.extra_open_args)
            self._extra_open_args = to_c_string_with_len(joined_extra_open_args)

            options.contents.transport.bin.extra_open_args = self._extra_open_args.ptr
            options.contents.transport.bin.extra_open_args_len = c_size_t(self._extra_open_args.len)

        if self.override_open_args is not None:
            joined_override_open_args = " ".join(self.override_open_args)
            self._override_open_args = to_c_string_with_len(joined_override_open_args)

            options.contents.transport.bin.override_open_args = self._override_open_args.ptr
            options.contents.transport.bin.override_open_args_len = c_size_t(
                self._override_open_args.len
            )

        if self.ssh_config_path is not None:
            self._ssh_config_path = to_c_string_with_len(self.ssh_config_path)

            options.contents.transport.bin.ssh_config_path = self._ssh_config_path.ptr
            options.contents.transport.bin.ssh_config_path_len = c_size_t(self._ssh_config_path.len)

        if self.known_hosts_path is not None:
            self._known_hosts_path = to_c_string_with_len(self.known_hosts_path)

            options.contents.transport.bin.known_hosts_path = self._known_hosts_path.ptr
            options.contents.transport.bin.known_hosts_path_len = c_size_t(
                self._known_hosts_path.len
            )

        if self.enable_strict_key is not None:
            options.contents.transport.bin.enable_strict_key = pointer(
                c_bool(self.enable_strict_key)
            )

        if self.term_height is not None:
            options.contents.transport.bin.term_height = pointer(c_uint16(self.term_height))

        if self.term_width is not None:
            options.contents.transport.bin.term_width = pointer(c_uint16(self.term_width))


@dataclass
class Ssh2Options(Options):
    """
    Options holds ssh2 transport options to pass to the ffi layer.

    Args:
        known_hosts_path: path to known hosts file
        libssh2_trace: enable libssh2 tracing
        keepalive_interval_s: seconds between ssh keepalives on the connection to `host` (with
            proxy jump: the jump host), sent while the connection is otherwise silent so that
            middleboxes with an idle timeout (nat, firewalls, proxies) do not drop it; 0 or unset
            disables keepalives
        proxy_jump_host: the end target host to proxy jump to
        proxy_jump_port: port of the end target host to proxy jump to
        proxy_jump_username: username for auth to end proxy jump host
        proxy_jump_password: password for auth to end proxy jump host
        proxy_jump_private_key_path: private key path for auth to end proxy jump host
        proxy_jump_private_key_passphrase: private key passphrase for auth to end proxy jump host
        proxy_jump_libssh2_trace: enable libssh2 tracing for the "inner" proxy jump session

    Returns:
        None

    Raises:
        N/A

    """

    known_hosts_path: str | None = None
    libssh2_trace: bool | None = None
    keepalive_interval_s: int | None = None

    proxy_jump_host: str | None = None
    proxy_jump_port: int | None = None
    proxy_jump_username: str | None = None
    proxy_jump_password: str | None = None
    proxy_jump_private_key_path: str | None = None
    proxy_jump_private_key_passphrase: str | None = None
    proxy_jump_libssh2_trace: bool | None = None

    _known_hosts_path: CStringWithLen | None = field(init=False, default=None, repr=False)
    _proxy_jump_host: CStringWithLen | None = field(init=False, default=None, repr=False)
    _proxy_jump_username: CStringWithLen | None = field(init=False, default=None, repr=False)
    _proxy_jump_password: CStringWithLen | None = field(init=False, default=None, repr=False)
    _proxy_jump_private_key_path: CStringWithLen | None = field(
        init=False, default=None, repr=False
    )
    _proxy_jump_private_key_passphrase: CStringWithLen | None = field(
        init=False, default=None, repr=False
    )

    def apply(self, *, options: DriverOptionsPointer) -> None:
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
        if self.known_hosts_path is not None:
            self._known_hosts_path = to_c_string_with_len(self.known_hosts_path)

            options.contents.transport.ssh2.known_hosts_path = self._known_hosts_path.ptr
            options.contents.transport.ssh2.known_hosts_path_len = c_size_t(
                self._known_hosts_path.len
            )

        if self.libssh2_trace is not None:
            options.contents.transport.ssh2.libssh2trace = pointer(c_bool(self.libssh2_trace))

        if self.keepalive_interval_s is not None:
            options.contents.transport.ssh2.keepalive_interval_s = pointer(
                c_uint32(self.keepalive_interval_s)
            )

        if self.proxy_jump_host is not None:
            self._apply_proxy_jump(options=options)

    def _apply_proxy_jump(self, *, options: DriverOptionsPointer) -> None:
        """
        Applies the proxy jump options to the given options struct.

        Only called when proxy_jump_host is set: the host *must* be applied first since we will
        check .? on the proxy jump object in the ffi option apply in zig, so we will crash if the
        host isnt set and something else is attempted to be set!

        Args:
            options: the options struct to write set options to

        Returns:
            None

        Raises:
            N/A

        """
        if self.proxy_jump_host is None:
            return

        self._proxy_jump_host = to_c_string_with_len(self.proxy_jump_host)

        options.contents.transport.ssh2.proxy_jump_host = self._proxy_jump_host.ptr
        options.contents.transport.ssh2.proxy_jump_host_len = c_size_t(self._proxy_jump_host.len)

        if self.proxy_jump_port is not None:
            options.contents.transport.ssh2.proxy_jump_port = pointer(
                c_uint16(self.proxy_jump_port)
            )

        if self.proxy_jump_username is not None:
            self._proxy_jump_username = to_c_string_with_len(self.proxy_jump_username)

            options.contents.transport.ssh2.proxy_jump_username = self._proxy_jump_username.ptr
            options.contents.transport.ssh2.proxy_jump_username_len = c_size_t(
                self._proxy_jump_username.len
            )

        if self.proxy_jump_password is not None:
            self._proxy_jump_password = to_c_string_with_len(self.proxy_jump_password)

            options.contents.transport.ssh2.proxy_jump_password = self._proxy_jump_password.ptr
            options.contents.transport.ssh2.proxy_jump_password_len = c_size_t(
                self._proxy_jump_password.len
            )

        if self.proxy_jump_private_key_path is not None:
            self._proxy_jump_private_key_path = to_c_string_with_len(
                self.proxy_jump_private_key_path
            )

            options.contents.transport.ssh2.proxy_jump_private_key_path = (
                self._proxy_jump_private_key_path.ptr
            )
            options.contents.transport.ssh2.proxy_jump_private_key_path_len = c_size_t(
                self._proxy_jump_private_key_path.len
            )

        if self.proxy_jump_private_key_passphrase is not None:
            self._proxy_jump_private_key_passphrase = to_c_string_with_len(
                self.proxy_jump_private_key_passphrase
            )

            options.contents.transport.ssh2.proxy_jump_private_key_passphrase = (
                self._proxy_jump_private_key_passphrase.ptr
            )
            options.contents.transport.ssh2.proxy_jump_private_key_passphrase_len = c_size_t(
                self._proxy_jump_private_key_passphrase.len
            )

        if self.proxy_jump_libssh2_trace is not None:
            options.contents.transport.ssh2.proxy_jump_libssh2trace = pointer(
                c_bool(self.proxy_jump_libssh2_trace)
            )


@dataclass
class TelnetOptions(Options):
    """
    Options holds telnet transport options to pass to the ffi layer.

    Args:
        N/A

    Returns:
        None

    Raises:
        N/A

    """

    def apply(self, *, options: DriverOptionsPointer) -> None:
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
        _ = options


@dataclass
class TestOptions(Options):
    """
    Options holds test transport options to pass to the ffi layer.

    Args:
        f: the file to load/read for the transport

    Returns:
        None

    Raises:
        N/A

    """

    f: str | None = None

    _f: CStringWithLen | None = field(init=False, default=None, repr=False)

    def apply(self, *, options: DriverOptionsPointer) -> None:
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
        if self.f is not None:
            self._f = to_c_string_with_len(self.f)

            options.contents.transport.test.f = self._f.ptr
            options.contents.transport.test.f_len = c_size_t(self._f.len)
