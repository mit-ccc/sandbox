"""Custom exceptions for the application."""


class ApplicationError(Exception):
    """Base exception for application-specific errors."""

    pass


class CorticoAPIError(ApplicationError):
    """Base exception for Cortico API errors."""

    pass


class AuthenticationError(CorticoAPIError):
    """Raised when authentication fails."""

    pass


class NetworkError(CorticoAPIError):
    """Raised when network request fails."""

    pass


class SessionExpiredError(ApplicationError):
    """Exception raised when user session expires and needs to log in again."""

    pass


class SyncError(ApplicationError):
    """Exception raised when data synchronization operations fail."""

    pass


class ValidationError(ApplicationError):
    """Raised when data validation fails."""

    pass
