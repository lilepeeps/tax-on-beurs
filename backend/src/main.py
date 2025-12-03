"""
Flask application factory and configuration.
Belgian Tax Form Browser Automation backend server.
"""

import os
import logging
from flask import Flask, jsonify
from flask_cors import CORS
from werkzeug.exceptions import HTTPException

# Import blueprints (will be created in subsequent tasks)
# from .api.data_routes import data_bp
# from .api.automation_routes import automation_bp
# from .api.health_routes import health_bp

from .database.db_manager import DatabaseManager
from .middleware.security import SecurityMiddleware
from .middleware.session_management import SessionManagement
from .utils.error_handler import setup_error_handlers


def create_app(config_name=None):
    """
    Flask application factory.
    
    Args:
        config_name: Configuration environment ('development', 'testing', 'production')
        
    Returns:
        Flask: Configured Flask application instance
    """
    app = Flask(__name__)
    
    # Load configuration
    config_name = config_name or os.getenv('FLASK_ENV', 'development')
    app.config.from_object(get_config_class(config_name))
    
    # Setup basic logging
    logging.basicConfig(
        level=getattr(logging, app.config.get('LOG_LEVEL', 'INFO')),
        format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
    )
    
    # Initialize database
    init_database(app)
    
    # Setup CORS
    setup_cors(app)
    
    # Initialize middleware
    init_middleware(app)
    
    # Setup error handlers
    setup_error_handlers(app)
    
    # Register blueprints
    register_blueprints(app)
    
    # Add health check route
    add_health_routes(app)
    
    app.logger.info(f"Flask application initialized in {config_name} mode")
    
    return app


def get_config_class(config_name):
    """Get configuration class based on environment."""
    import sys
    import os
    
    # Add the parent directory to path to access config module
    parent_dir = os.path.dirname(os.path.dirname(os.path.dirname(__file__)))
    if parent_dir not in sys.path:
        sys.path.append(parent_dir)
    
    from config.app_config import DevelopmentConfig, TestingConfig, ProductionConfig
    
    config_classes = {
        'development': DevelopmentConfig,
        'testing': TestingConfig,
        'production': ProductionConfig
    }
    
    return config_classes.get(config_name, DevelopmentConfig)


def init_database(app):
    """Initialize database connection and run migrations."""
    try:
        db_manager = DatabaseManager(app.config['DATABASE_URL'])
        
        # Store database manager in app context
        app.db_manager = db_manager
        
        # Run migrations if auto-migrate is enabled
        if app.config.get('AUTO_MIGRATE', False):
            from .database.migrations import MigrationManager
            migration_manager = MigrationManager(
                database_url=app.config['DATABASE_URL'],
                migrations_dir=os.path.join(os.path.dirname(__file__), 'database', 'migrations', 'versions')
            )
            migration_manager.migrate_up()
            app.logger.info("Database migrations completed")
        
    except Exception as e:
        app.logger.error(f"Database initialization failed: {e}")
        raise


def setup_cors(app):
    """Setup CORS configuration."""
    cors_origins = app.config.get('CORS_ORIGINS', ['http://localhost:3000'])
    
    CORS(app, 
         origins=cors_origins,
         supports_credentials=True,
         methods=['GET', 'POST', 'PUT', 'DELETE', 'OPTIONS'],
         allow_headers=['Content-Type', 'Authorization', 'X-Requested-With', 'X-CSRF-Token']
    )
    
    app.logger.info(f"CORS configured for origins: {cors_origins}")


def init_middleware(app):
    """Initialize application middleware."""
    # Security middleware (CSRF, headers, etc.)
    security_middleware = SecurityMiddleware(app)
    
    # Session management middleware
    session_middleware = SessionManagement(app)
    
    app.logger.info("Middleware initialized")


def register_blueprints(app):
    """Register all API blueprints."""
    blueprints = []
    
    # Health check blueprint (will be implemented in T018)
    try:
        from .api.health_routes import health_bp
        blueprints.append(('health_bp', health_bp, '/api/health'))
    except ImportError:
        app.logger.warning("Health routes blueprint not available")
    
    # Data API blueprint (will be implemented in T017)
    try:
        from .api.data_routes import data_bp
        blueprints.append(('data_bp', data_bp, '/api/data'))
    except ImportError:
        app.logger.debug("Data routes blueprint not yet implemented")
    
    # Automation API blueprint (will be implemented in T030)
    try:
        from .api.automation_routes import automation_bp
        blueprints.append(('automation_bp', automation_bp, '/api/automation'))
    except ImportError:
        app.logger.debug("Automation routes blueprint not yet implemented")
    
    # Audit API blueprint (will be implemented in T040)
    try:
        from .api.audit_routes import audit_bp
        blueprints.append(('audit_bp', audit_bp, '/api/audit'))
    except ImportError:
        app.logger.debug("Audit routes blueprint not yet implemented")
    
    # Register available blueprints
    for name, blueprint, url_prefix in blueprints:
        app.register_blueprint(blueprint, url_prefix=url_prefix)
        app.logger.info(f"Registered blueprint: {name} at {url_prefix}")


def add_health_routes(app):
    """Add basic health check routes if health blueprint not available."""
    
    @app.route('/api/health', methods=['GET'])
    def basic_health_check():
        """Basic health check endpoint."""
        try:
            # Check database connectivity
            db_healthy = True
            if hasattr(app, 'db_manager'):
                try:
                    app.db_manager.test_connection()
                except Exception:
                    db_healthy = False
            
            status = 'healthy' if db_healthy else 'unhealthy'
            
            return jsonify({
                'status': status,
                'service': 'Belgian Tax Form Automation API',
                'version': '1.0.0',
                'environment': app.config.get('ENV', 'unknown'),
                'database': 'connected' if db_healthy else 'disconnected',
                'timestamp': app.db_manager.get_current_timestamp() if db_healthy else None
            }), 200 if db_healthy else 503
            
        except Exception as e:
            app.logger.error(f"Health check failed: {e}")
            return jsonify({
                'status': 'error',
                'service': 'Belgian Tax Form Automation API',
                'error': 'Health check failed'
            }), 500

    @app.route('/api/health/readiness', methods=['GET'])
    def readiness_check():
        """Kubernetes readiness probe endpoint."""
        try:
            # Check all required services
            checks = {
                'database': False,
                'configuration': bool(app.config.get('SECRET_KEY')),
                'logging': bool(app.logger.handlers)
            }
            
            # Test database connection
            if hasattr(app, 'db_manager'):
                try:
                    app.db_manager.test_connection()
                    checks['database'] = True
                except Exception:
                    pass
            
            all_ready = all(checks.values())
            
            return jsonify({
                'ready': all_ready,
                'checks': checks,
                'service': 'Belgian Tax Form Automation API'
            }), 200 if all_ready else 503
            
        except Exception as e:
            app.logger.error(f"Readiness check failed: {e}")
            return jsonify({
                'ready': False,
                'error': 'Readiness check failed'
            }), 503

    @app.route('/api/health/liveness', methods=['GET'])
    def liveness_check():
        """Kubernetes liveness probe endpoint."""
        return jsonify({
            'alive': True,
            'service': 'Belgian Tax Form Automation API',
            'uptime': 'active'
        }), 200


# Application instance for debugging and development
if __name__ == '__main__':
    app = create_app()
    
    # Development server configuration
    host = os.getenv('FLASK_HOST', '127.0.0.1')
    port = int(os.getenv('FLASK_PORT', 8000))
    debug = os.getenv('FLASK_DEBUG', 'True').lower() in ('true', '1', 'yes')
    
    app.logger.info(f"Starting development server on {host}:{port} (debug={debug})")
    app.run(host=host, port=port, debug=debug)