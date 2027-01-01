"""Custom errors for Halp."""


class MankierCommandNotFoundError(Exception):
    """Raised when a command is not found on mankier.com."""

    def __init__(
        self,
        msg: str | None = None,
        e: Exception | None = None,
        *args: str | int,
        **kwargs: int | str | bool,
    ) -> None:
        formatted_msg = (
            f"Command not found on mankier.com: {msg}"
            if msg
            else "Command not found on mankier.com"
        )
        if e:
            formatted_msg += f"\nRaised from: {e.__class__.__name__}: {e}"
        super().__init__(formatted_msg, *args, **kwargs)


class NoFilesFoundError(Exception):
    """Raised when no files are found to parse."""

    def __init__(
        self,
        msg: str | None = None,
        e: Exception | None = None,
        *args: str | int,
        **kwargs: int | str | bool,
    ) -> None:
        formatted_msg = (
            f"No files are found to parse: {msg}"
            if msg
            else "No files are found to parse. Check your glob patterns in the configuration file."
        )
        if e:
            formatted_msg += f"\nRaised from: {e.__class__.__name__}: {e}"
        super().__init__(formatted_msg, *args, **kwargs)


class AppDirectoryError(Exception):
    """Raised when the app directory is not configured correctly."""

    def __init__(
        self,
        msg: str | None = None,
        e: Exception | None = None,
        *args: str | int,
        **kwargs: int | str | bool,
    ) -> None:
        formatted_msg = (
            f"The app directory is not configured correctly: {msg}"
            if msg
            else "The app directory is not configured correctly"
        )
        if e:
            formatted_msg += f"\nRaised from: {e.__class__.__name__}: {e}"
        super().__init__(formatted_msg, *args, **kwargs)
