"""Errors raised below the HTTP layer; main.py turns them into responses."""


class AppError(Exception):
    status_code = 400
    message = "Request could not be processed"

    def __init__(self, message: str | None = None):
        super().__init__(message or self.message)
        self.message = message or self.message


class AuthenticationError(AppError):
    status_code = 401
    message = "Not authenticated"


class PermissionDenied(AppError):
    status_code = 403
    message = "Permission denied"


class NotFoundError(AppError):
    status_code = 404
    message = "Not found"


class ServiceUnavailable(AppError):
    status_code = 503


class RuleError(AppError):
    """A business rule does not allow this."""

    status_code = 422


class ConflictError(AppError):
    status_code = 409
    message = "Already exists"
