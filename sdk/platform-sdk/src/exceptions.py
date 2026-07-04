"""Common exception types for the platform."""


class PlatformError(Exception):
    """Base exception for platform errors."""

    def __init__(self, message: str, error_code: str = "INTERNAL_ERROR") -> None:
        """Initialize platform error.

        Args:
            message: Error message
            error_code: Error code for API responses
        """
        self.message = message
        self.error_code = error_code
        super().__init__(message)

    def to_dict(self) -> dict[str, str]:
        """Convert exception to dictionary for API response.

        Returns:
            Dictionary with error and code
        """
        return {
            "error": self.message,
            "code": self.error_code,
        }


class ValidationError(PlatformError):
    """Raised when input validation fails."""

    def __init__(self, message: str) -> None:
        """Initialize validation error."""
        super().__init__(message, "VALIDATION_ERROR")


class NotFoundError(PlatformError):
    """Raised when requested resource is not found."""

    def __init__(self, message: str) -> None:
        """Initialize not found error."""
        super().__init__(message, "NOT_FOUND")


class AuthenticationError(PlatformError):
    """Raised when authentication fails."""

    def __init__(self, message: str) -> None:
        """Initialize authentication error."""
        super().__init__(message, "AUTHENTICATION_ERROR")


class AuthorizationError(PlatformError):
    """Raised when user lacks required permissions."""

    def __init__(self, message: str) -> None:
        """Initialize authorization error."""
        super().__init__(message, "AUTHORIZATION_ERROR")


class InvalidRequestError(PlatformError):
    """Raised when request is malformed or invalid."""

    def __init__(self, message: str) -> None:
        """Initialize invalid request error."""
        super().__init__(message, "INVALID_REQUEST")


class ExternalServiceError(PlatformError):
    """Raised when external service call fails."""

    def __init__(self, service_name: str, message: str) -> None:
        """Initialize external service error.

        Args:
            service_name: Name of external service
            message: Error message
        """
        full_message = f"{service_name}: {message}"
        super().__init__(full_message, "EXTERNAL_SERVICE_ERROR")
        self.service_name = service_name


class DatabaseError(PlatformError):
    """Raised when database operation fails."""

    def __init__(self, message: str) -> None:
        """Initialize database error."""
        super().__init__(message, "DATABASE_ERROR")


class CacheError(PlatformError):
    """Raised when cache operation fails."""

    def __init__(self, message: str) -> None:
        """Initialize cache error."""
        super().__init__(message, "CACHE_ERROR")


class ConfigurationError(PlatformError):
    """Raised when configuration is invalid."""

    def __init__(self, message: str) -> None:
        """Initialize configuration error."""
        super().__init__(message, "CONFIGURATION_ERROR")
