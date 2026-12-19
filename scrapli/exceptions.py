"""scrapli.exceptions"""


class ScrapliException(Exception):
    """Base Exception for all scrapli exceptions"""


class LibScrapliException(ScrapliException):
    """Exception raised when encountering errors loading libscrapli shared library"""


class OptionsException(ScrapliException):
    """Exception raised when encountering errors applying options"""


class AllocationException(ScrapliException):
    """Exception raised when encountering errors allocating a cli/netconf object"""


class FFIException(ScrapliException):
    """Exception raised when encountering errors at the ffi boundary"""


class NotOpenedException(ScrapliException):
    """Exception raised when attempting to call methods of cli/netconf object and ptr is None"""


class OperationException(ScrapliException):
    """Exception raised when an error is returned from an operation"""


class ParsingException(ScrapliException):
    """Exception raised when parsing (usually cli) output fails"""


class NoMessagesException(ScrapliException):
    """Exception raised when attempting to request notifications or subscriptions and none exist"""


class OutOfMememoryException(ScrapliException, MemoryError):
    """Exception raised when allocations in libscrapli fail"""


class EOFException(ScrapliException, EOFError):
    """Exception raised when libscrapli returns an EOF"""


class CancelledException(ScrapliException):
    """Exception raised when libscrapli returns an error due to an operation being cancelled"""


class TimeoutException(ScrapliException, TimeoutError):
    """Exception raised when libscrapli returns an error due to an operation being timed out"""


class DriverException(ScrapliException):
    """Exception raised when libscrapli returns a driver error"""


class SessionException(ScrapliException):
    """Exception raised when libscrapli returns a session error"""


class TransportException(ScrapliException):
    """Exception raised when libscrapli returns a transport error"""


class InvalidArgumentException(ScrapliException):
    """Exception raised when libscrapli returns an invalid argument error"""


# mirrors libscrapli's toFfiResult mapping (zig error -> ffi result code) so a given error resolves
# to the same exception whether it arrives as an operation error name or an ffi return code
_LIBSCRAPLI_ERROR_NAME_EXCEPTIONS: dict[str, type[ScrapliException]] = {
    "OutOfMemory": OutOfMememoryException,
    "EOF": EOFException,
    "Cancelled": CancelledException,
    "TimeoutExceeded": TimeoutException,
    "Driver": DriverException,
    "Session": SessionException,
    "Transport": TransportException,
    "Operation": OperationException,
}


def operation_exception(error_name: str, last_error: str) -> ScrapliException:
    """
    Build the exception for an operation libscrapli reported as failed.

    Args:
        error_name: the libscrapli (zig) error name the operation failed with
        last_error: the (possibly empty) human readable last error message from libscrapli

    Returns:
        ScrapliException: the libscrapli exception matching the error name (i.e. TimeoutException
            for TimeoutExceeded), OperationException if the name is not one we know

    Raises:
        N/A

    """
    exc_type = _LIBSCRAPLI_ERROR_NAME_EXCEPTIONS.get(error_name)

    message = "operation failed"
    if exc_type is None:
        # include the raw name since it tells the user more than a generic failure does
        exc_type = OperationException
        message += f" ({error_name})"

    if last_error:
        message += f": {last_error}"

    return exc_type(message)
