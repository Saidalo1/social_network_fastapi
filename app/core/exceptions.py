"""Custom domain-specific exceptions to decouple services from the HTTP layer."""


class DomainException(Exception):
    """Base exception for all domain-related errors."""
    def __init__(self, message: str):
        super().__init__(message)
        self.message = message


class AuthenticationException(DomainException):
    """Raised when authentication fails (credentials, missing, or expired tokens)."""
    pass


class ForbiddenException(DomainException):
    """Raised when access is unauthorized or permissions are violated."""
    pass


class NotFoundException(DomainException):
    """Raised when a requested database entity is not found."""
    pass


class ValidationException(DomainException):
    """Raised when business logic validation fails (e.g. constraints, duplicate emails)."""
    pass
