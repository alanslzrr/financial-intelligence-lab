"""
centralized exception handling.

we define custom domain exceptions and handlers that convert
them into standardized http responses.

this lets us:
- separate business logic from http details
- keep error responses consistent
- centralize error logging
"""
from fastapi import Request, status
from fastapi.responses import JSONResponse
from typing import Any, Dict


class AppException(Exception):
    """
    base exception for the app.

    all domain exceptions inherit from this.
    this lets us catch all business exceptions in a uniform way.
    """
    def __init__(self, message: str, status_code: int = 400, details: Dict[str, Any] = None):
        self.message = message
        self.status_code = status_code
        self.details = details or {}
        super().__init__(self.message)


class NotFoundError(AppException):
    """resource not found (404)."""
    def __init__(self, resource: str, identifier: str = None):
        message = f"{resource} no encontrado"
        if identifier:
            message = f"{resource} '{identifier}' no encontrado"
        super().__init__(message, status_code=status.HTTP_404_NOT_FOUND)


class AlreadyExistsError(AppException):
    """resource already exists (409 conflict)."""
    def __init__(self, resource: str, identifier: str = None):
        message = f"{resource} ya existe"
        if identifier:
            message = f"{resource} '{identifier}' ya existe"
        super().__init__(message, status_code=status.HTTP_409_CONFLICT)


class ValidationError(AppException):
    """data validation error (422)."""
    def __init__(self, message: str, field: str = None):
        details = {"field": field} if field else {}
        super().__init__(message, status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, details=details)


class AuthenticationError(AppException):
    """authentication error (401)."""
    def __init__(self, message: str = "credenciales invalidas"):
        super().__init__(message, status_code=status.HTTP_401_UNAUTHORIZED)


class AuthorizationError(AppException):
    """authorization/permissions error (403)."""
    def __init__(self, message: str = "no tienes permiso para realizar esta accion"):
        super().__init__(message, status_code=status.HTTP_403_FORBIDDEN)


class BusinessRuleError(AppException):
    """business rule violation (400)."""
    def __init__(self, message: str):
        super().__init__(message, status_code=status.HTTP_400_BAD_REQUEST)


class InsufficientFundsError(BusinessRuleError):
    """not enough quantity for the operation."""
    def __init__(self, asset: str, available: str, requested: str):
        message = f"cantidad insuficiente de {asset}: disponible {available}, solicitado {requested}"
        super().__init__(message)


class ExternalServiceError(AppException):
    """external service error (502 bad gateway)."""
    def __init__(self, service: str, message: str = None):
        msg = f"error en servicio externo: {service}"
        if message:
            msg = f"{msg} - {message}"
        super().__init__(msg, status_code=status.HTTP_502_BAD_GATEWAY)


async def app_exception_handler(request: Request, exc: AppException) -> JSONResponse:
    """
    handler for app exceptions.

    this converts AppException and its subclasses into standardized json responses.

    response format:
    {
        "error": true,
        "message": "error description",
        "details": {...}  // optional
    }
    """
    content = {
        "error": True,
        "message": exc.message,
    }
    
    if exc.details:
        content["details"] = exc.details
    
    return JSONResponse(
        status_code=exc.status_code,
        content=content
    )


async def value_error_handler(request: Request, exc: ValueError) -> JSONResponse:
    """
    handler for ValueError.

    this catches validation errors that come from business logic.
    """
    return JSONResponse(
        status_code=status.HTTP_400_BAD_REQUEST,
        content={
            "error": True,
            "message": str(exc)
        }
    )


async def generic_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """
    handler for unhandled exceptions.

    this catches any unexpected exception and returns a 500 error.
    in production we should log the full error.
    """
    # in dev we can show the error, in production we dont
    # TODO: add logging
    return JSONResponse(
        status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        content={
            "error": True,
            "message": "error interno del servidor"
        }
    )


def register_exception_handlers(app):
    """
    registers all exception handlers on the fastapi app.

    we call this in main.py after creating the app:
        app = FastAPI()
        register_exception_handlers(app)

    args:
        app: FastAPI instance
    """
    app.add_exception_handler(AppException, app_exception_handler)
    app.add_exception_handler(ValueError, value_error_handler)
    # uncomment to catch all exceptions:
    # app.add_exception_handler(Exception, generic_exception_handler)

