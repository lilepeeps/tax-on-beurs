"""
Error handling infrastructure for Flask application.
Provides custom exception classes and standardized error responses.
"""

import logging
import traceback
from datetime import datetime
from typing import Dict, Any, Optional, Tuple

from flask import Flask, jsonify, request, g
from werkzeug.exceptions import HTTPException, RequestTimeout, TooManyRequests
from werkzeug.http import HTTP_STATUS_CODES


# Custom Exception Classes

class ValidationError(Exception):
    """Raised when request data validation fails."""
    
    def __init__(self, message: str, field: str = None, code: str = 'VALIDATION_ERROR'):
        self.message = message
        self.field = field
        self.code = code
        super().__init__(message)


class BusinessLogicError(Exception):
    """Raised when business logic validation fails."""
    
    def __init__(self, message: str, code: str = 'BUSINESS_LOGIC_ERROR'):
        self.message = message
        self.code = code
        super().__init__(message)


class DatabaseError(Exception):
    """Raised when database operations fail."""
    
    def __init__(self, message: str, operation: str = None, code: str = 'DATABASE_ERROR'):
        self.message = message
        self.operation = operation
        self.code = code
        super().__init__(message)


class AutomationError(Exception):
    """Raised when browser automation operations fail."""
    
    def __init__(self, message: str, step: str = None, code: str = 'AUTOMATION_ERROR'):
        self.message = message
        self.step = step
        self.code = code
        super().__init__(message)


class SecurityError(Exception):
    """Raised when security violations are detected."""
    
    def __init__(self, message: str, code: str = 'SECURITY_ERROR'):
        self.message = message
        self.code = code
        super().__init__(message)


class ConfigurationError(Exception):
    """Raised when configuration is invalid or missing."""
    
    def __init__(self, message: str, setting: str = None, code: str = 'CONFIGURATION_ERROR'):
        self.message = message
        self.setting = setting
        self.code = code
        super().__init__(message)


# Error Handler Setup

def setup_error_handlers(app: Flask) -> None:
    """Setup comprehensive error handlers for Flask application."""
    
    # Custom application errors
    
    @app.errorhandler(ValidationError)
    def handle_validation_error(error: ValidationError) -> Tuple[Dict[str, Any], int]:
        """Handle validation errors."""
        response = create_error_response(
            error_code=error.code,
            message=error.message,
            status_code=400,
            field=error.field
        )
        app.logger.warning(f"Validation error: {error.message} (field: {error.field})")
        return response, 400
    
    @app.errorhandler(BusinessLogicError)
    def handle_business_logic_error(error: BusinessLogicError) -> Tuple[Dict[str, Any], int]:
        """Handle business logic errors."""
        response = create_error_response(
            error_code=error.code,
            message=error.message,
            status_code=422
        )
        app.logger.warning(f"Business logic error: {error.message}")
        return response, 422
    
    @app.errorhandler(DatabaseError)
    def handle_database_error(error: DatabaseError) -> Tuple[Dict[str, Any], int]:
        """Handle database errors."""
        response = create_error_response(
            error_code=error.code,
            message="Database operation failed",
            status_code=500,
            operation=error.operation
        )
        app.logger.error(f"Database error: {error.message} (operation: {error.operation})")
        return response, 500
    
    @app.errorhandler(AutomationError)
    def handle_automation_error(error: AutomationError) -> Tuple[Dict[str, Any], int]:
        """Handle browser automation errors."""
        response = create_error_response(
            error_code=error.code,
            message=error.message,
            status_code=422,
            step=error.step
        )
        app.logger.error(f"Automation error: {error.message} (step: {error.step})")
        return response, 422
    
    @app.errorhandler(SecurityError)
    def handle_security_error(error: SecurityError) -> Tuple[Dict[str, Any], int]:
        """Handle security errors."""
        response = create_error_response(
            error_code=error.code,
            message="Security violation detected",
            status_code=403
        )
        app.logger.error(f"Security error: {error.message}")
        return response, 403
    
    @app.errorhandler(ConfigurationError)
    def handle_configuration_error(error: ConfigurationError) -> Tuple[Dict[str, Any], int]:
        """Handle configuration errors."""
        response = create_error_response(
            error_code=error.code,
            message="Configuration error",
            status_code=500,
            setting=error.setting
        )
        app.logger.error(f"Configuration error: {error.message} (setting: {error.setting})")
        return response, 500
    
    # HTTP errors
    
    @app.errorhandler(400)
    def handle_bad_request(error) -> Tuple[Dict[str, Any], int]:
        """Handle bad request errors."""
        response = create_error_response(
            error_code='BAD_REQUEST',
            message='The request could not be understood by the server',
            status_code=400
        )
        app.logger.warning(f"Bad request: {request.url}")
        return response, 400
    
    @app.errorhandler(401)
    def handle_unauthorized(error) -> Tuple[Dict[str, Any], int]:
        """Handle unauthorized errors."""
        response = create_error_response(
            error_code='UNAUTHORIZED',
            message='Authentication is required',
            status_code=401
        )
        app.logger.warning(f"Unauthorized access attempt: {request.remote_addr}")
        return response, 401
    
    @app.errorhandler(403)
    def handle_forbidden(error) -> Tuple[Dict[str, Any], int]:
        """Handle forbidden errors."""
        response = create_error_response(
            error_code='FORBIDDEN',
            message='Access to this resource is forbidden',
            status_code=403
        )
        app.logger.warning(f"Forbidden access attempt: {request.remote_addr} -> {request.url}")
        return response, 403
    
    @app.errorhandler(404)
    def handle_not_found(error) -> Tuple[Dict[str, Any], int]:
        """Handle not found errors."""
        response = create_error_response(
            error_code='NOT_FOUND',
            message='The requested resource was not found',
            status_code=404
        )
        app.logger.info(f"Resource not found: {request.url}")
        return response, 404
    
    @app.errorhandler(405)
    def handle_method_not_allowed(error) -> Tuple[Dict[str, Any], int]:
        """Handle method not allowed errors."""
        response = create_error_response(
            error_code='METHOD_NOT_ALLOWED',
            message=f'The {request.method} method is not allowed for this resource',
            status_code=405
        )
        app.logger.warning(f"Method not allowed: {request.method} {request.url}")
        return response, 405
    
    @app.errorhandler(408)
    def handle_request_timeout(error) -> Tuple[Dict[str, Any], int]:
        """Handle request timeout errors."""
        response = create_error_response(
            error_code='REQUEST_TIMEOUT',
            message='The request timed out',
            status_code=408
        )
        app.logger.warning(f"Request timeout: {request.url}")
        return response, 408
    
    @app.errorhandler(413)
    def handle_payload_too_large(error) -> Tuple[Dict[str, Any], int]:
        """Handle payload too large errors."""
        response = create_error_response(
            error_code='PAYLOAD_TOO_LARGE',
            message='The request payload is too large',
            status_code=413
        )
        app.logger.warning(f"Payload too large: {request.url}")
        return response, 413
    
    @app.errorhandler(422)
    def handle_unprocessable_entity(error) -> Tuple[Dict[str, Any], int]:
        """Handle unprocessable entity errors."""
        response = create_error_response(
            error_code='UNPROCESSABLE_ENTITY',
            message='The request was well-formed but contains invalid data',
            status_code=422
        )
        app.logger.warning(f"Unprocessable entity: {request.url}")
        return response, 422
    
    @app.errorhandler(429)
    def handle_too_many_requests(error) -> Tuple[Dict[str, Any], int]:
        """Handle rate limiting errors."""
        response = create_error_response(
            error_code='TOO_MANY_REQUESTS',
            message='Too many requests. Please try again later',
            status_code=429
        )
        app.logger.warning(f"Rate limited: {request.remote_addr}")
        return response, 429
    
    @app.errorhandler(500)
    def handle_internal_server_error(error) -> Tuple[Dict[str, Any], int]:
        """Handle internal server errors."""
        response = create_error_response(
            error_code='INTERNAL_SERVER_ERROR',
            message='An internal server error occurred',
            status_code=500
        )
        app.logger.error(f"Internal server error: {str(error)}\n{traceback.format_exc()}")
        return response, 500
    
    @app.errorhandler(502)
    def handle_bad_gateway(error) -> Tuple[Dict[str, Any], int]:
        """Handle bad gateway errors."""
        response = create_error_response(
            error_code='BAD_GATEWAY',
            message='Bad gateway error',
            status_code=502
        )
        app.logger.error(f"Bad gateway: {str(error)}")
        return response, 502
    
    @app.errorhandler(503)
    def handle_service_unavailable(error) -> Tuple[Dict[str, Any], int]:
        """Handle service unavailable errors."""
        response = create_error_response(
            error_code='SERVICE_UNAVAILABLE',
            message='The service is temporarily unavailable',
            status_code=503
        )
        app.logger.error(f"Service unavailable: {str(error)}")
        return response, 503
    
    # Generic HTTP exception handler
    
    @app.errorhandler(HTTPException)
    def handle_http_exception(error: HTTPException) -> Tuple[Dict[str, Any], int]:
        """Handle generic HTTP exceptions."""
        response = create_error_response(
            error_code=error.name.upper().replace(' ', '_'),
            message=error.description or HTTP_STATUS_CODES.get(error.code, 'Unknown error'),
            status_code=error.code
        )
        app.logger.warning(f"HTTP exception {error.code}: {error.description}")
        return response, error.code
    
    # Generic exception handler (catch-all)
    
    @app.errorhandler(Exception)
    def handle_generic_exception(error: Exception) -> Tuple[Dict[str, Any], int]:
        """Handle any uncaught exceptions."""
        response = create_error_response(
            error_code='UNEXPECTED_ERROR',
            message='An unexpected error occurred',
            status_code=500
        )
        app.logger.error(f"Unexpected error: {str(error)}\n{traceback.format_exc()}")
        return response, 500
    
    app.logger.info("Error handlers registered")


def create_error_response(
    error_code: str,
    message: str,
    status_code: int,
    **kwargs
) -> Dict[str, Any]:
    """
    Create standardized error response.
    
    Args:
        error_code: Machine-readable error code
        message: Human-readable error message
        status_code: HTTP status code
        **kwargs: Additional error context
    
    Returns:
        Standardized error response dictionary
    """
    response = {
        'error': {
            'code': error_code,
            'message': message,
            'status_code': status_code,
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'request_id': getattr(g, 'request_id', 'unknown'),
            'path': request.path if request else 'unknown'
        }
    }
    
    # Add additional context
    for key, value in kwargs.items():
        if value is not None:
            response['error'][key] = value
    
    return response


def log_error(
    logger: logging.Logger,
    error: Exception,
    context: Optional[Dict[str, Any]] = None,
    level: int = logging.ERROR
) -> None:
    """
    Log error with context information.
    
    Args:
        logger: Logger instance
        error: Exception to log
        context: Additional context information
        level: Logging level
    """
    error_info = {
        'error_type': error.__class__.__name__,
        'error_message': str(error),
        'request_id': getattr(g, 'request_id', 'unknown'),
        'timestamp': datetime.utcnow().isoformat() + 'Z'
    }
    
    if request:
        error_info.update({
            'method': request.method,
            'path': request.path,
            'remote_addr': request.remote_addr,
            'user_agent': request.headers.get('User-Agent', 'unknown')
        })
    
    if context:
        error_info.update(context)
    
    if level >= logging.ERROR:
        error_info['traceback'] = traceback.format_exc()
    
    logger.log(level, f"Error occurred: {error_info}")


# Utility functions for error handling

def is_safe_to_expose_error(error: Exception) -> bool:
    """
    Determine if error details are safe to expose to client.
    
    Args:
        error: Exception to check
        
    Returns:
        True if error can be safely exposed, False otherwise
    """
    safe_error_types = (
        ValidationError,
        BusinessLogicError,
        AutomationError,
        HTTPException
    )
    
    return isinstance(error, safe_error_types)


def sanitize_error_message(message: str) -> str:
    """
    Sanitize error message to remove sensitive information.
    
    Args:
        message: Original error message
        
    Returns:
        Sanitized error message
    """
    # Remove common sensitive patterns
    sensitive_patterns = [
        r'password["\s]*[:=]["\s]*[^\s"]+',
        r'token["\s]*[:=]["\s]*[^\s"]+',
        r'secret["\s]*[:=]["\s]*[^\s"]+',
        r'key["\s]*[:=]["\s]*[^\s"]+',
        r'/[A-Za-z]:[\\\/][^\s]+',  # Windows paths
        r'/home/[^\s]+',             # Linux paths
        r'/Users/[^\s]+',            # macOS paths
    ]
    
    import re
    sanitized = message
    for pattern in sensitive_patterns:
        sanitized = re.sub(pattern, '[REDACTED]', sanitized, flags=re.IGNORECASE)
    
    return sanitized


def get_error_context() -> Dict[str, Any]:
    """
    Get current request context for error reporting.
    
    Returns:
        Dictionary with current request context
    """
    context = {
        'timestamp': datetime.utcnow().isoformat() + 'Z',
        'request_id': getattr(g, 'request_id', 'unknown')
    }
    
    if request:
        context.update({
            'method': request.method,
            'path': request.path,
            'query_string': request.query_string.decode('utf-8'),
            'remote_addr': request.remote_addr,
            'user_agent': request.headers.get('User-Agent', 'unknown')[:200],  # Truncate long user agents
            'content_length': request.content_length,
            'content_type': request.content_type
        })
    
    return context