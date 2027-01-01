"""Custom errors for Halp."""


class MankierCommandNotFoundError(Exception):
    """Raised when a command is not found on mankier.com."""

    def __init__(self, msg: str | None = None) -> None:
        super().__init__(
            f"Command not found on mankier.com: {msg}"
            if msg
            else "Command not found on mankier.com"
        )


class NoFilesFoundError(Exception):
    """Raised when no files are found to parse."""

    def __init__(self, msg: str | None = None) -> None:
        super().__init__(
            f"No files are found to parse: {msg}"
            if msg
            else "No files are found to parse. Check your glob patterns in the configuration file."
        )


class AppDirectoryError(Exception):
    """Raised when the app directory is not configured correctly."""

    def __init__(self, msg: str | None = None) -> None:
        super().__init__(
            f"The app directory is not configured correctly: {msg}"
            if msg
            else "The app directory is not configured correctly"
        )
