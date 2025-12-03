"""
Flask application factory for Belgian Tax Form Browser Automation.

Implements app factory pattern with blueprint registration, configuration management,
error handling, and security middleware integration.
"""

import os
import logging
from typing import Optional, Dict, Any
from pathlib import Path

from flask import Flask, request, jsonify, g
from flask.logging import default_handler
from werkzeug.exceptions import HTTPException

# Import configuration and database
from .config.settings import Config, get_config
from .database.db_manager import DatabaseManager, create_database_manager
from .models import Base, get_all_models

# Import blueprints (will be created in subsequent tasks)
# from .api.automation import automation_bp
# from .api.session import session_bp
# from .api.health import health_bp

# Import middleware (will be created in subsequent tasks)
# from .middleware.security import SecurityMiddleware
# from .middleware.cors import setup_cors
# from .middleware.rate_limiter import setup_rate_limiting

logger = logging.getLogger(__name__)


def create_app(config_name: str = None) -> Flask:
    """
    Flask application factory.
    
    Args:
        config_name: Configuration environment name (development, production, testing)
        
    Returns:
        Configured Flask application instance
    """
    app = Flask(__name__)
    
    # Load configuration
    config = get_config(config_name)
    app.config.from_object(config)
    
    # Initialize extensions and database
    init_database(app)
    init_logging(app)
    init_middleware(app)
    register_blueprints(app)
    register_error_handlers(app)
    register_request_handlers(app)
    
    logger.info(f"Flask app created with config: {config_name or 'default'}")
    return app


def init_database(app: Flask) -> None:
    """Initialize database connection and create tables."""
    try:
        # Create database manager
        db_manager = create_database_manager(
            database_url=app.config['DATABASE_URL'],
            encryption_key=app.config.get('DATABASE_ENCRYPTION_KEY')
        )
        
        # Store in app context
        app.db_manager = db_manager
        
        # Create tables if they don't exist
        db_manager.create_tables(Base.metadata)
        
        logger.info("Database initialized successfully")
        
    except Exception as e:
        logger.error(f"Failed to initialize database: {e}")
        raise


def init_logging(app: Flask) -> None:
    """Configure application logging."""
    try:
        # Remove default handler to avoid duplicate logs
        app.logger.removeHandler(default_handler)
        
        # Set logging level
        log_level = getattr(logging, app.config.get('LOG_LEVEL', 'INFO').upper())
        app.logger.setLevel(log_level)
        
        # Import and setup custom logger (will be created in T013)
        # from .utils.logger import setup_logger
        # setup_logger(app)
        
        logger.info("Logging configured successfully")
        
    except Exception as e:
        logger.error(f"Failed to configure logging: {e}")


def init_middleware(app: Flask) -> None:
    """Initialize security and request middleware."""
    try:
        # Security middleware (will be implemented in T009)
        # SecurityMiddleware(app)
        
        # CORS configuration (localhost only as per constitution)
        # setup_cors(app)
        
        # Rate limiting
        # setup_rate_limiting(app)
        
        # Basic security headers for now
        @app.after_request
        def add_security_headers(response):
            """Add basic security headers."""
            response.headers['X-Content-Type-Options'] = 'nosniff'
            response.headers['X-Frame-Options'] = 'DENY'
            response.headers['X-XSS-Protection'] = '1; mode=block'
            response.headers['Strict-Transport-Security'] = 'max-age=31536000; includeSubDomains'
            
            # Constitutional requirement: localhost only
            if not request.remote_addr in ['127.0.0.1', '::1', 'localhost']:
                logger.warning(f"Non-localhost access attempt from: {request.remote_addr}")
                response.status_code = 403
                response.data = b'Access restricted to localhost only'
            
            return response
        
        logger.info("Middleware initialized successfully")
        
    except Exception as e:
        logger.error(f"Failed to initialize middleware: {e}")


def register_blueprints(app: Flask) -> None:
    """Register API blueprints."""
    try:
        # Health check endpoint (basic implementation)
        @app.route('/health', methods=['GET'])
        def health_check():
            """Basic health check endpoint."""
            try:
                # Test database connection
                health_status = app.db_manager.health_check()
                
                return jsonify({
                    "status": "healthy",
                    "database": health_status,
                    "environment": app.config.get('FLASK_ENV', 'unknown'),
                    "version": "1.0.0"
                }), 200
                
            except Exception as e:
                logger.error(f"Health check failed: {e}")
                return jsonify({
                    "status": "unhealthy",
                    "error": str(e)
                }), 503
        
        # API blueprints (will be registered as they're created)
        # app.register_blueprint(automation_bp, url_prefix='/api/automation')
        # app.register_blueprint(session_bp, url_prefix='/api/session')
        # app.register_blueprint(health_bp, url_prefix='/api/health')
        
        logger.info("Blueprints registered successfully")
        
    except Exception as e:
        logger.error(f"Failed to register blueprints: {e}")


def register_error_handlers(app: Flask) -> None:
    """Register global error handlers."""
    
    @app.errorhandler(HTTPException)
    def handle_http_exception(e):
        """Handle HTTP exceptions with JSON response."""
        logger.warning(f"HTTP {e.code} error: {e.description}")
        
        return jsonify({
            "error": {
                "code": e.code,
                "name": e.name,
                "description": e.description
            }
        }), e.code
    
    @app.errorhandler(Exception)
    def handle_general_exception(e):
        """Handle general exceptions with JSON response."""
        logger.error(f"Unhandled exception: {e}", exc_info=True)
        
        # Don't expose internal errors in production
        if app.config.get('FLASK_ENV') == 'production':
            error_message = "Internal server error"
        else:
            error_message = str(e)
        
        return jsonify({
            "error": {
                "code": 500,
                "name": "Internal Server Error",
                "description": error_message
            }
        }), 500
    
    @app.errorhandler(404)
    def handle_not_found(e):
        """Handle 404 errors with JSON response."""
        return jsonify({
            "error": {
                "code": 404,
                "name": "Not Found",
                "description": "The requested resource was not found"
            }
        }), 404
    
    @app.errorhandler(403)
    def handle_forbidden(e):
        """Handle 403 errors with JSON response."""
        return jsonify({
            "error": {
                "code": 403,
                "name": "Forbidden",
                "description": "Access to this resource is forbidden"
            }
        }), 403


def register_request_handlers(app: Flask) -> None:
    """Register request lifecycle handlers."""
    
    @app.before_request
    def before_request():
        """Execute before each request."""
        # Store request ID for logging
        g.request_id = request.headers.get('X-Request-ID', 
                                         f"req_{id(request)}")
        
        # Constitutional compliance: localhost only
        if request.remote_addr not in ['127.0.0.1', '::1']:
            logger.warning(f"Non-localhost access blocked: {request.remote_addr}")
            return jsonify({
                "error": {
                    "code": 403,
                    "name": "Forbidden",
                    "description": "Access restricted to localhost only"
                }
            }), 403
        
        # Start request timing
        g.start_time = request.start_time if hasattr(request, 'start_time') else None
    
    @app.after_request
    def after_request(response):
        """Execute after each request."""
        # Log request completion
        logger.info(f"Request {g.get('request_id')} completed: "
                   f"{request.method} {request.path} -> {response.status_code}")
        
        return response
    
    @app.teardown_appcontext
    def close_db_session(error):
        """Close database session after request."""
        if hasattr(g, 'db_session'):
            g.db_session.close()


def init_app_context(app: Flask) -> None:
    """Initialize application context and dependencies."""
    with app.app_context():
        # Perform any additional initialization
        pass


# Application factory for different environments
def create_development_app() -> Flask:
    """Create Flask app for development environment."""
    return create_app('development')


def create_production_app() -> Flask:
    """Create Flask app for production environment."""
    return create_app('production')


def create_testing_app() -> Flask:
    """Create Flask app for testing environment."""
    return create_app('testing')


# Entry point for running the application
if __name__ == '__main__':
    app = create_development_app()
    
    # Constitutional requirement: localhost only, port 8000
    app.run(
        host='127.0.0.1',
        port=8000,
        debug=app.config.get('DEBUG', False),
        threaded=True
    )